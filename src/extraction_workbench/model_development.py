"""Explicit fixed-observation development preparation/run; no labels or layout inference.

All permanent commands are operator-run. Source snapshots and declarations are frozen before
inference; old terminal attempts and artifacts are read-only. This is not a public API route.
"""

import argparse
import json
import time
from datetime import UTC, datetime
from html import escape
from pathlib import Path
from threading import Event
from typing import Annotated, Any, Final, Literal, cast
from uuid import UUID, uuid4, uuid5

from alembic import command
from alembic.config import Config
from pydantic import Field, model_validator
from sqlalchemy import text

from extraction_workbench.adapters.ollama import (
    ModelError,
    ModelIdentity,
    ModelProbe,
    verify_compatibility,
)
from extraction_workbench.artifacts import ArtifactStore
from extraction_workbench.baseline import (
    MAX_RECORD,
    BaselineError,
    SourceInput,
    checked_file,
    code_identity,
    digest,
    encoded,
    finish,
    new_root,
    read_file,
    write_file,
)
from extraction_workbench.config import ProcessingProfile, canonical_sha256, load_profile
from extraction_workbench.contracts import (
    Artifact,
    Attempt,
    Document,
    Failure,
    PageObservation,
    Sha256,
    SourceObject,
    StrictRecord,
    Usage,
)
from extraction_workbench.evaluation import SavedPrediction, State
from extraction_workbench.mapping import (
    LABEL_PAIR_VERSION,
    BoundaryPolicy,
    check_document_boundary,
    declarations_sha256,
    freeze_mapping_units,
)
from extraction_workbench.pipeline import ModelMappingStage, PipelineError, PipelineRun
from extraction_workbench.provider_contracts import ROLES, UnitContractError, UnitDeclaration
from extraction_workbench.storage import Journal, journal_engine

ROOT = Path(__file__).resolve().parents[2]
PLAN_VERSION: Final = "extract-source-plan-v1"


class SavedCase(StrictRecord):
    input: SourceInput
    source: SourceObject
    document: Document
    result: PipelineRun


class CaseDeclaration(StrictRecord):
    case_id: Annotated[str, Field(pattern=r"^dev-[0-9]{3}$")]
    source_sha256: Sha256
    document_id: UUID
    source_attempt_id: UUID
    observation_sha256: Annotated[tuple[Sha256, ...], Field(min_length=1, max_length=10)]
    declarations: Annotated[tuple[UnitDeclaration, ...], Field(max_length=100_000)]
    unresolved: Literal["not_grouped", "layout_unresolved", "boundary_rejected"] | None

    @model_validator(mode="after")
    def one_outcome(self) -> "CaseDeclaration":
        if bool(self.declarations) == (self.unresolved is not None):
            raise ValueError("declarations_or_unresolved_required")
        return self


class SourcePlan(StrictRecord):
    version: Literal["extract-source-plan-v1"]
    source_ready_sha256: Sha256
    configuration_sha256: Sha256
    boundary_policy: BoundaryPolicy
    cases: Annotated[tuple[CaseDeclaration, ...], Field(min_length=1, max_length=12)]


def load_run(root: Path, expected_ready: str) -> tuple[SavedCase, ...]:
    """Authenticate the explicit saved snapshot; never consult its independent dataset/labels."""
    raw = read_file(root, "READY.json")
    if digest(raw) != expected_ready:
        raise BaselineError("source_ready_mismatch")
    receipt = json.loads(raw)
    files = receipt.get("files")
    if (
        receipt.get("version") != "extract-audited-rules-batch-v1"
        or not isinstance(files, dict)
        or not 1 <= len(files) <= 128
    ):
        raise BaselineError("invalid_source_run")
    for name, sha in files.items():
        checked_file(root, name, sha)

    def read(name: str) -> bytes:
        if name not in files:
            raise BaselineError("missing_source_member")
        return checked_file(root, name, files[name])

    inputs = tuple(
        SourceInput.model_validate_json(encoded(s)) for s in json.loads(read("source-inputs.json"))
    )
    ids = tuple(s.case_id for s in inputs)
    if (
        not 1 <= len(inputs) <= 12
        or len(set(ids)) != len(ids)
        or receipt.get("intended_case_count") != len(inputs)
        or receipt.get("prediction_count") != len(inputs)
        or receipt.get("execution_complete") is not True
        or receipt.get("unpredicted_case_ids") != []
    ):
        raise BaselineError("incomplete_source_denominator")
    cases = []
    for item in inputs:
        prefix = f"cases/{item.case_id}"
        ingestion = json.loads(read(prefix + "/ingestion.json"))
        source = SourceObject.model_validate_json(encoded(ingestion["source"]))
        document = Document.model_validate_json(encoded(ingestion["document"]))
        result = PipelineRun.model_validate_json(read(prefix + "/pipeline.json"))
        if (
            (source.content_sha256, source.byte_count) != (item.sha256, item.byte_count)
            or document.source_sha256 != source.content_sha256
            or result.attempt.document_id != document.document_id
            or result.attempt.state not in {"succeeded", "failed", "interrupted"}
            or tuple(p.page_number for p in result.observations)
            != tuple(range(1, source.page_count + 1))
            or any(p.state != "observed" for p in result.observations)
        ):
            raise BaselineError("invalid_saved_case")
        # Pure resolver validation includes attempt/source membership and canonical geometry.
        decision = check_document_boundary(source, document, result.attempt, result.observations)
        if decision.failure and decision.failure.code in {"invalid_evidence", "invalid_geometry"}:
            raise BaselineError("invalid_saved_evidence")
        cases.append(SavedCase(input=item, source=source, document=document, result=result))
    observation_ids = [p.observation_id for c in cases for p in c.result.observations]
    if len(set(observation_ids)) != len(observation_ids):
        raise BaselineError("duplicate_saved_identity")
    if len({c.document.document_id for c in cases}) != len(cases) or len(
        {c.result.attempt.attempt_id for c in cases}
    ) != len(cases):
        raise BaselineError("duplicate_saved_identity")
    return tuple(cases)


def template(cases: tuple[SavedCase, ...], ready: str, profile: ProcessingProfile) -> SourcePlan:
    return SourcePlan(
        version=PLAN_VERSION,
        source_ready_sha256=ready,
        configuration_sha256=profile.configuration_sha256,
        boundary_policy=LABEL_PAIR_VERSION,
        cases=tuple(
            CaseDeclaration(
                case_id=c.input.case_id,
                source_sha256=c.source.content_sha256,
                document_id=c.document.document_id,
                source_attempt_id=c.result.attempt.attempt_id,
                observation_sha256=tuple(canonical_sha256(p) for p in c.result.observations),
                declarations=(),
                unresolved="not_grouped",
            )
            for c in cases
        ),
    )


def validate_plan(
    plan: SourcePlan, cases: tuple[SavedCase, ...], ready: str, profile: ProcessingProfile
) -> list[dict[str, Any]]:
    """No inference: validate exact all-case joins and existing complete-unit/row/context bounds."""
    plan = SourcePlan.model_validate_json(plan.model_dump_json())
    if (
        profile.mode != "model"
        or plan.source_ready_sha256 != ready
        or plan.configuration_sha256 != profile.configuration_sha256
        or tuple(c.case_id for c in plan.cases) != tuple(c.input.case_id for c in cases)
    ):
        raise BaselineError("source_plan_join_mismatch")
    report = []
    for declaration, saved in zip(plan.cases, cases, strict=True):
        source, document, prior = saved.source, saved.document, saved.result
        if (
            declaration.source_sha256 != source.content_sha256
            or declaration.document_id != document.document_id
            or declaration.source_attempt_id != prior.attempt.attempt_id
            or declaration.observation_sha256
            != tuple(canonical_sha256(p) for p in prior.observations)
        ):
            raise BaselineError("source_plan_join_mismatch")
        old = check_document_boundary(source, document, prior.attempt, prior.observations)
        new = check_document_boundary(
            source, document, prior.attempt, prior.observations, policy=plan.boundary_policy
        )
        units = None
        if declaration.declarations:
            # Ephemeral pure planning identity, never persisted or passed to an actual provider.
            attempt = prior.attempt.model_copy(
                update=dict(
                    attempt_id=uuid5(
                        prior.attempt.attempt_id, PLAN_VERSION + profile.configuration_sha256
                    ),
                    state="created",
                    started_at=None,
                    finished_at=None,
                    reason=None,
                    profile_id=profile.profile_id,
                    configuration_sha256=profile.configuration_sha256,
                )
            )
            pages = tuple(
                p.model_copy(update={"attempt_id": attempt.attempt_id}) for p in prior.observations
            )
            frozen = freeze_mapping_units(
                source, document, attempt, pages, declaration.declarations, profile
            )
            if not {"header", "totals"} <= {u.unit.kind for u in frozen.units}:
                raise BaselineError("incomplete_source_plan")
            units = len(frozen.units)
        report.append(
            dict(
                case_id=declaration.case_id,
                original_boundary=old.model_dump(mode="json"),
                selected_boundary=new.model_dump(mode="json"),
                unresolved=declaration.unresolved,
                unit_count=units,
                model_eligible=new.accepted and units is not None,
                model_invoked=False,
                model_quality="unmeasured",
            )
        )
    return report


def artifacts(saved: SavedCase) -> dict[UUID, Artifact]:
    source = saved.source
    original = Artifact(
        artifact_id=source.artifact_id,
        content_sha256=source.content_sha256,
        byte_count=source.byte_count,
        kind="original",
        media_type=source.detected_media_type,
        internal_locator=f"objects/{source.artifact_id.hex}/data",
    )
    records = {a.artifact_id: a for a in saved.result.artifacts}
    records[original.artifact_id] = original
    needed = {i for p in saved.result.observations for i in p.source_artifact_ids}
    needed.add(original.artifact_id)
    if not needed <= records.keys():
        raise BaselineError("missing_saved_artifact")
    return {identity: records[identity] for identity in sorted(needed, key=str)}


def artifact_bytes(root: Path, artifact: Artifact) -> bytes:
    # Locator must agree with the host UUID, not arbitrary document-supplied path metadata.
    if artifact.internal_locator != f"objects/{artifact.artifact_id.hex}/data":
        raise BaselineError("invalid_saved_artifact")
    raw = checked_file(
        root / "artifacts", artifact.internal_locator, artifact.content_sha256, MAX_RECORD
    )
    if len(raw) != artifact.byte_count:
        raise BaselineError("saved_artifact_size_mismatch")
    return raw


def prepare(
    source_run: Path,
    ready: str,
    profile: ProcessingProfile,
    output: Path,
    *,
    plan: SourcePlan | None = None,
) -> dict[str, Any]:
    """Create a fresh immutable catalog/template or validated plan pack; no provider/runtime."""
    cases = load_run(source_run, ready)
    catalog = plan is None
    plan = template(cases, ready, profile) if plan is None else plan
    report = validate_plan(plan, cases, ready, profile)
    implementation = code_identity()
    output = new_root(output, (source_run,))
    hashes: dict[str, str] = {}
    write_file(output, "plan.json", plan.model_dump_json(indent=2).encode(), hashes)
    write_file(output, "configuration.json", profile.model_dump_json().encode(), hashes)
    write_file(output, "preflight.json", encoded(report), hashes)
    write_file(output, "unit-roles.json", encoded(ROLES), hashes)
    html = [
        '<!doctype html><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" '
        "content=\"default-src 'none'; img-src 'self'; style-src 'unsafe-inline'\">"
        "<title>T029 source grouping review</title><style>body{font:16px sans-serif;margin:2rem}"
        "td,th{border:1px solid #aaa;padding:.5rem;overflow-wrap:anywhere}"
        "table{border-collapse:collapse;width:100%}"
        "img{max-width:100%;border:1px solid #aaa}code{overflow-wrap:anywhere}</style>"
        "<h1>T029 source grouping review</h1><p>Saved source evidence; "
        "no model responses or labels. All cases retained. Inspect document boundary, "
        "ordered groups and context before inference.</p>"
    ]
    for saved, declaration, outcome in zip(cases, plan.cases, report, strict=True):
        prefix = f"cases/{saved.input.case_id}"
        write_file(output, prefix + "/snapshot.json", saved.model_dump_json().encode(), hashes)
        records = artifacts(saved)
        original = records[saved.source.artifact_id]
        suffix = {"application/pdf": ".pdf", "image/png": ".png", "image/jpeg": ".jpg"}[
            original.media_type
        ]
        name = prefix + "/source" + suffix
        write_file(output, name, artifact_bytes(source_run, original), hashes)
        old_failure = outcome["original_boundary"]["failure"]
        old_status = old_failure["code"] if old_failure else "accepted"
        html.append(
            f'<h2 id="{saved.input.case_id}">{saved.input.case_id}</h2>'
            f'<p><a href="{name}">Original source</a>; '
            f"old boundary: {escape(old_status)}; "
            f"selected eligible: {outcome['model_eligible']}; "
            f"unresolved: {declaration.unresolved}</p>"
        )
        groups = {
            rid: f"unit {n} / {d.kind} / group {g}"
            for n, d in enumerate(declaration.declarations)
            for g, group in enumerate(d.groups)
            for rid in group
        }
        for page in saved.result.observations:
            html.append(f"<h3>Page {page.page_number}: {escape(str(page.method))}</h3>")
            # Retain all source-linked images; do not guess which preprocessing frame they show.
            for identity in page.source_artifact_ids:
                artifact = records[identity]
                if artifact.media_type == "image/png":
                    name = prefix + f"/{identity}.png"
                    if name not in hashes:
                        write_file(output, name, artifact_bytes(source_run, artifact), hashes)
                    html.append(
                        f"<p>Retained image {identity}; consult saved geometry/frame.</p>"
                        f'<img alt="Retained page image" src="{name}">'
                    )
            html.append(
                "<table><tr><th>Order / region</th><th>Observed text</th>"
                "<th>Canonical box</th><th>Proposed group</th></tr>"
            )
            for n, region in enumerate(page.regions):
                html.append(
                    f"<tr><td>{n}<br><code>{region.region_id}</code></td>"
                    f"<td>{escape(region.text or '[unreadable]')}</td>"
                    f"<td>{escape(str(region.canonical_bbox))}</td>"
                    f"<td>{escape(groups.get(region.region_id, 'UNASSIGNED'))}</td></tr>"
                )
            html.append("</table>")
        html.append(
            f'<p><a href="{prefix}/snapshot.json">Exact saved observations, '
            "regions and tokens</a></p>"
        )
    html_bytes = "\n".join(html).encode()
    if len(html_bytes) > MAX_RECORD:
        raise BaselineError("review_output_limit_exceeded")
    write_file(output, "index.html", html_bytes, hashes)
    if len(hashes) > 512:
        raise BaselineError("review_member_limit_exceeded")
    return finish(
        output,
        dict(
            version="extract-source-catalog-v1" if catalog else "extract-source-prepared-v1",
            source_ready_sha256=ready,
            source_plan_sha256=canonical_sha256(plan),
            configuration_sha256=profile.configuration_sha256,
            case_count=len(cases),
            eligible_count=sum(c["model_eligible"] for c in report),
            model_request_count=0,
            model_quality="unmeasured",
            visual_review="unreviewed",
            preparation_code_identity=implementation,
        ),
        hashes,
    )


def rebind(
    saved: SavedCase,
    journal: Journal,
    files: ArtifactStore,
    stage: ModelMappingStage,
    profile: ProcessingProfile,
    root: Path,
) -> tuple[SourceObject, Document, Attempt, tuple[PageObservation, ...], dict[str, Any]]:
    """Copy verified evidence; preserve observation/region/token IDs, record every changed ID."""
    copied = {}
    existing = journal.get_source(saved.source.content_sha256)
    for old, artifact in artifacts(saved).items():
        if old == saved.source.artifact_id and existing is not None:
            prior = journal.get_artifact(existing.artifact_id)
            if prior is None:
                raise BaselineError("missing_runtime_original")
            copied[old] = prior
            continue
        raw = artifact_bytes(root, artifact)
        copied[old] = files.put(
            (raw,),
            kind=artifact.kind,
            media_type=artifact.media_type,
            max_bytes=MAX_RECORD,
            expected_sha256=artifact.content_sha256,
            expected_byte_count=artifact.byte_count,
        )
    original = copied[saved.source.artifact_id]
    source = saved.source.model_copy(update={"artifact_id": original.artifact_id})
    document = saved.document.model_copy(
        update={"document_id": uuid4(), "created_at": datetime.now(UTC)}
    )
    journal.add_document(
        source,
        document,
        original,
        verify=lambda a: files.read_bytes(a.artifact_id, lookup=lambda _: a, max_bytes=MAX_RECORD),
    )
    attempt = Attempt(
        attempt_id=uuid4(),
        document_id=document.document_id,
        retry_of_attempt_id=None,
        profile_id=profile.profile_id,
        configuration_sha256=profile.configuration_sha256,
        version_manifest=stage.version_manifest(profile),
        state="created",
        started_at=None,
        finished_at=None,
        reason=None,
    )
    journal.create_attempt(attempt)
    attempt = attempt.model_copy(update={"state": "running", "started_at": datetime.now(UTC)})
    journal.update_attempt(attempt)
    for artifact in copied.values():
        journal.register_artifact(
            artifact,
            attempt.attempt_id,
            verify=lambda a: files.read_bytes(
                a.artifact_id, lookup=lambda _: a, max_bytes=MAX_RECORD
            ),
        )
    pages = tuple(
        p.model_copy(
            update={
                "attempt_id": attempt.attempt_id,
                "source_artifact_ids": tuple(copied[i].artifact_id for i in p.source_artifact_ids),
            }
        )
        for p in saved.result.observations
    )
    for page in pages:
        pending = page.model_copy(
            update=dict(
                state="pending",
                method=None,
                routing_signals=None,
                geometry=None,
                text=None,
                regions=(),
                tokens=(),
                source_artifact_ids=(),
            )
        )
        journal.save_page(pending)
        journal.save_page(pending.model_copy(update={"state": "observing"}))
        journal.save_page(page)
    join = dict(
        source_document_id=str(saved.document.document_id),
        document_id=str(document.document_id),
        source_attempt_id=str(saved.result.attempt.attempt_id),
        attempt_id=str(attempt.attempt_id),
        original_observation_sha256=[canonical_sha256(p) for p in saved.result.observations],
        rebound_observation_sha256=[canonical_sha256(p) for p in pages],
        artifacts=[
            dict(original_id=str(old), new_id=str(a.artifact_id), sha256=a.content_sha256)
            for old, a in copied.items()
        ],
    )
    return source, document, attempt, pages, join


def run(
    source_run: Path,
    prepared: Path,
    expected_ready: str,
    profile: ProcessingProfile,
    proof: Path,
    output: Path,
    *,
    reviewed_plan: str,
    probe: ModelProbe | None = None,
    execution_kind: Literal["real_adapter", "simulated"] = "real_adapter",
    cancelled: Event | None = None,
) -> tuple[dict[str, Any], int]:
    """Explicit operator execution only; every case survives, errors never cause corpus trimming."""
    receipt = json.loads(read_file(prepared, "READY.json"))
    if (
        digest(read_file(prepared, "READY.json")) != expected_ready
        or receipt.get("version") != "extract-source-prepared-v1"
    ):
        raise BaselineError("prepared_identity_mismatch")
    if not isinstance(receipt.get("files"), dict) or not 1 <= len(receipt["files"]) <= 512:
        raise BaselineError("invalid_prepared_members")
    for name, sha in receipt["files"].items():
        checked_file(prepared, name, sha)
    plan = SourcePlan.model_validate_json(
        checked_file(prepared, "plan.json", receipt["files"]["plan.json"])
    )
    if canonical_sha256(plan) != reviewed_plan or receipt["source_plan_sha256"] != reviewed_plan:
        raise BaselineError("reviewed_plan_mismatch")
    cases = load_run(source_run, plan.source_ready_sha256)
    validation = validate_plan(plan, cases, plan.source_ready_sha256, profile)
    if not any(c["model_eligible"] for c in validation):
        raise BaselineError("no_model_eligible_cases")
    identity = ModelIdentity.model_validate_json(
        encoded(json.loads(read_file(proof, "READY.json"))["identity"])
    )
    verify_compatibility(
        proof, profile, identity, prompt_revision="quotes-v3", source_revision="labelled-table-v2"
    )
    implementation = code_identity()
    if (probe is None) != (execution_kind == "real_adapter"):
        raise BaselineError("explicit_simulation_required")
    # Validate all source-linked artifacts before creating a new runtime or invoking a model.
    for saved in cases:
        for artifact in artifacts(saved).values():
            artifact_bytes(source_run, artifact)
    output = new_root(output, (source_run, prepared, proof))
    hashes: dict[str, str] = {}
    write_file(output, "plan.json", plan.model_dump_json().encode(), hashes)
    write_file(output, "configuration.json", profile.model_dump_json().encode(), hashes)
    write_file(output, "preflight.json", encoded(validation), hashes)
    engine = journal_engine(output / "journal.sqlite")
    predictions = []
    outcomes = []
    exit_code = 0
    cancelled = cancelled if cancelled is not None else Event()
    retained_calls = 0
    try:
        cfg = Config(str(ROOT / "alembic.ini"))
        with engine.begin() as connection:
            cfg.attributes["connection"] = connection
            command.upgrade(cfg, "0001_extract_journal")
        journal = Journal(engine)
        with ArtifactStore(output / "artifacts", create=True) as files:
            for saved, declared, eligibility in zip(cases, plan.cases, validation, strict=True):
                prefix = f"cases/{saved.input.case_id}"
                origin = time.monotonic()
                stage = ModelMappingStage(
                    journal,
                    files,
                    compatibility_root=proof,
                    compatibility_source_revision="labelled-table-v2",
                    identity=identity,
                    probe=probe,
                    boundary_policy=plan.boundary_policy,
                    source_plan_sha256=reviewed_plan,
                    source_declaration_sha256=declarations_sha256(declared.declarations),
                )
                try:
                    source, document, attempt, pages, join = rebind(
                        saved, journal, files, stage, profile, source_run
                    )
                    write_file(output, prefix + "/identity-join.json", encoded(join), hashes)
                    write_file(
                        output, prefix + "/started.json", attempt.model_dump_json().encode(), hashes
                    )
                    invoked = False
                    if not eligibility["model_eligible"] or cancelled.is_set():
                        failure = Failure(
                            code="attempt_interrupted"
                            if cancelled.is_set()
                            else (
                                "source_plan_unresolved"
                                if declared.unresolved
                                else "unclassifiable_document"
                            ),
                            message="Prerequisites unresolved; model not invoked.",
                            stage="evaluation"
                            if cancelled.is_set()
                            else ("mapping_plan" if declared.unresolved else "document_boundary"),
                            document_id=document.document_id,
                            attempt_id=attempt.attempt_id,
                            page_number=None,
                            unit_id=None,
                            limit_name=None,
                            configured_limit=None,
                            observed_value=None,
                            retryable=False,
                        )
                        terminal = attempt.model_copy(
                            update={
                                "state": "interrupted" if cancelled.is_set() else "failed",
                                "finished_at": datetime.now(UTC),
                                "reason": failure,
                            }
                        )
                        journal.update_attempt(terminal)
                        result = PipelineRun(
                            attempt=terminal,
                            candidate=None,
                            observations=pages,
                            workers=(),
                            artifacts=(),
                        )
                    else:
                        invoked = True
                        result = stage.run(
                            source,
                            document,
                            attempt,
                            pages,
                            declared.declarations,
                            profile,
                            deadline=origin + profile.limits.attempt_deadline_seconds,
                            cancelled=cancelled,
                        )
                    if result.attempt.state == "interrupted":
                        cancelled.set()
                    terminal_state = result.attempt.state
                    if terminal_state not in {"succeeded", "failed", "interrupted"}:
                        raise BaselineError("nonterminal_model_result")
                    with journal.engine.connect() as connection:
                        call_count = int(
                            connection.execute(
                                text("SELECT count(*) FROM model_calls WHERE attempt_id=:id"),
                                {"id": str(attempt.attempt_id)},
                            ).scalar_one()
                        )
                    retained_calls += call_count
                    write_file(
                        output, prefix + "/pipeline.json", result.model_dump_json().encode(), hashes
                    )
                    predictions.append(
                        SavedPrediction(
                            case_id=saved.input.case_id,
                            source_sha256=source.content_sha256,
                            configuration_sha256=profile.configuration_sha256,
                            code_identity=implementation,
                            mode="model" if execution_kind == "real_adapter" else "simulated",
                            execution_kind=execution_kind,
                            document_id=document.document_id,
                            attempt_id=attempt.attempt_id,
                            state=cast(State, terminal_state),
                            candidate=result.candidate,
                            error=result.attempt.reason,
                            duration=time.monotonic() - origin,
                            usage=Usage(input_tokens=None, output_tokens=None),
                            trace_artifact_ids=tuple(
                                a.artifact_id
                                for a in result.artifacts
                                if a.kind.startswith("trace")
                            ),
                            version_manifest=attempt.version_manifest,
                        ).model_dump(mode="json")
                    )
                    outcomes.append(
                        dict(
                            case_id=saved.input.case_id,
                            state=result.attempt.state,
                            model_eligible=eligibility["model_eligible"],
                            model_execution="attempted" if invoked else "not_invoked",
                            retained_model_call_count=call_count,
                            error_code=result.attempt.reason.code
                            if result.attempt.reason
                            else None,
                        )
                    )
                    if result.attempt.state != "succeeded":
                        exit_code = 1
                except (Exception, KeyboardInterrupt) as error:
                    # Unknown journal/publication state is not an invented terminal prediction.
                    outcomes.append(
                        dict(
                            case_id=saved.input.case_id,
                            state="execution_error",
                            model_behavior="unmeasured",
                            error_code=(
                                str(error)
                                if isinstance(error, (BaselineError, PipelineError))
                                else error.code
                                if isinstance(error, ModelError)
                                else "fixed_observation_execution_error"
                            ),
                            diagnostic_type=type(error).__name__,
                        )
                    )
                    exit_code = 1
                    if isinstance(error, KeyboardInterrupt):
                        cancelled.set()
            with journal.engine.connect() as connection:
                retained_calls = int(
                    connection.execute(text("SELECT count(*) FROM model_calls")).scalar_one()
                )
    finally:
        engine.dispose()
    write_file(output, "predictions.json", encoded(predictions), hashes)
    write_file(output, "outcomes.json", encoded(outcomes), hashes)
    if cancelled.is_set():
        exit_code = 130
    missing = [
        c.input.case_id for c in cases if c.input.case_id not in {p["case_id"] for p in predictions}
    ]
    return finish(
        output,
        dict(
            version="extract-fixed-model-batch-v1",
            source_ready_sha256=plan.source_ready_sha256,
            prepared_ready_sha256=expected_ready,
            source_plan_sha256=reviewed_plan,
            code_identity=implementation,
            execution_kind=execution_kind,
            intended_case_count=len(cases),
            prediction_count=len(predictions),
            unpredicted_case_ids=missing,
            execution_complete=not missing and not cancelled.is_set(),
            extraction_exit_code=exit_code,
            model_quality="unscored" if retained_calls else "unmeasured",
            retained_model_call_count=retained_calls,
            boundary_policy=plan.boundary_policy,
        ),
        hashes,
    ), exit_code


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("catalog", "prepare", "run"))
    parser.add_argument("--source-run", type=Path, required=True)
    parser.add_argument(
        "--source-ready", required=True, help="SHA256 of the frozen source READY.json"
    )
    parser.add_argument("--profile", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--plan", type=Path)
    parser.add_argument("--prepared", type=Path)
    parser.add_argument("--prepared-ready")
    parser.add_argument("--reviewed-plan")
    parser.add_argument("--proof", type=Path)
    args = parser.parse_args(argv)
    try:
        profile = load_profile(args.profile)
        if args.operation == "run":
            if not all((args.prepared, args.prepared_ready, args.reviewed_plan, args.proof)):
                parser.error(
                    "run requires --prepared, --prepared-ready, --reviewed-plan and --proof"
                )
            run_plan = SourcePlan.model_validate_json(read_file(args.prepared, "plan.json"))
            if run_plan.source_ready_sha256 != args.source_ready:
                raise BaselineError("source_ready_mismatch")
            receipt, status = run(
                args.source_run,
                args.prepared,
                args.prepared_ready,
                profile,
                args.proof,
                args.output,
                reviewed_plan=args.reviewed_plan,
            )
        else:
            if args.operation == "prepare" and args.plan is None:
                parser.error("prepare requires an operator-authored --plan")
            plan = (
                None
                if args.plan is None
                else SourcePlan.model_validate_json(read_file(args.plan.parent, args.plan.name))
            )
            if args.operation == "catalog" and plan is not None:
                parser.error("catalog creates an unresolved template; use prepare for --plan")
            receipt = prepare(args.source_run, args.source_ready, profile, args.output, plan=plan)
            status = 0
        print(json.dumps(receipt, sort_keys=True))
        return status
    except (ValueError, OSError, KeyError, TypeError) as error:
        code = (
            str(error)
            if isinstance(error, (BaselineError, UnitContractError, PipelineError))
            else error.code
            if isinstance(error, ModelError)
            else "output_exists"
            if isinstance(error, FileExistsError)
            else "fixed_observation_operation_failed"
        )
        print(json.dumps({"error_code": code, "quality_gate": "not_assessed"}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
