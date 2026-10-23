"""T037 explicit development operator plus fabricated controls; never held-out grading.

Extraction uses public sources only. prepare/eval are separate learner-invoked expectation
consumers. Ordinary mentor pytest uses temporary synthetic corpora only.
"""

import argparse
import hashlib
import html
import importlib.util
import json
import signal
import subprocess
import sys
import threading
import time
from collections import Counter
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from pydantic import TypeAdapter

from extraction_workbench import corpus as c
from extraction_workbench import fixtures
from extraction_workbench.api import SavedEvaluationManifest, Workbench, safe_error
from extraction_workbench.artifacts import ArtifactStore
from extraction_workbench.baseline import (
    BaselineError,
    checked_file,
    code_identity,
    digest,
    encoded,
    finish,
    new_root,
    project_label,
    read_file,
    write_file,
)
from extraction_workbench.config import ProcessingProfile, load_profile
from extraction_workbench.contracts import Failure, Usage, VersionManifest
from extraction_workbench.evaluation import (
    LABEL_VERSION,
    SCORER_VERSION,
    ExpectedCase,
    SavedPrediction,
    ScoreDataset,
)
from extraction_workbench.evidence import EvidenceResolver
from extraction_workbench.ingestion import IngestionResult
from extraction_workbench.pipeline import (
    AuditedStackedRoutedPipeline,
    NativePipeline,
    PipelineRun,
    RobustAuditedRoutedPipeline,
    RobustNativePipeline,
    RoutedPipeline,
    StackedNativePipeline,
    _manifest,
)
from extraction_workbench.storage import journal_engine

ROOT = Path(__file__).resolve().parents[2]
CASE_IDS = tuple(f"dev-{i:03}" for i in range(1, 81))


def development_manifest(root, expected_ready):
    """Public metadata/source bytes only; never inspect actual independent labels here."""
    manifest, sha = c._ready(root)
    if sha != expected_ready:
        raise BaselineError("corpus_ready_mismatch")
    c._verify_initial_lineage(manifest)
    if manifest.get("schema_version") != "extract-full-development-v1":
        raise BaselineError("development_schema_mismatch")
    if tuple(r["record_id"] for r in manifest["records"]) != CASE_IDS:
        raise BaselineError("eighty_case_membership_required")
    if manifest["smoke_record_ids"] != list(CASE_IDS[:10]):
        raise BaselineError("smoke_membership_mismatch")
    public = tuple(
        c._parse(c.PublicRecord, r, "invalid_record") for r in manifest["public_records"]
    )
    c._validate_records(public, ("dev-a", "dev-b", "dev-c", "dev-d"))
    if [
        c._public(r, hashlib.sha256(fixtures._json(r)).hexdigest()) for r in manifest["records"]
    ] != list(public):
        raise BaselineError("public_source_join_mismatch")
    for r in manifest["records"]:
        data = checked_file(root, r["source"]["path"], r["source"]["sha256"], 20_000_000)
        if len(data) != r["source"]["byte_count"]:
            raise BaselineError("source_size_mismatch")
    return manifest, read_file(root, "manifest.json", c.MAX_INPUT)


def _identities():
    return dict(
        support_sha256=digest(Path(__file__).read_bytes()),
        scorer_version=SCORER_VERSION,
        scorer_sha256=digest((ROOT / "src/extraction_workbench/evaluation.py").read_bytes()),
        lock_sha256=digest((ROOT / "uv.lock").read_bytes()),
    )


def _failure(code, document_id=None, attempt_id=None):
    return Failure(
        code=code,
        message=code,
        stage="development",
        document_id=document_id,
        attempt_id=attempt_id,
        page_number=None,
        unit_id=None,
        limit_name=None,
        configured_limit=None,
        observed_value=None,
        retryable=False,
    )


def extract_development(
    root, output, profile, *, corpus_ready, pipeline="native", cancelled=None, audit=None
):
    """Explicit operation in a fresh runtime; select native, routed or stacked-native."""
    if profile.mode != "rules" or pipeline not in {
        "native",
        "routed",
        "stacked-native",
        "stacked-ocr",
        "robust-native",
        "robust-ocr",
    }:
        raise BaselineError("explicit_rules_pipeline_required")
    if (pipeline in {"stacked-ocr", "robust-ocr"}) != (audit is not None):
        raise BaselineError("explicit_ocr_audit_required")
    manifest, payload = development_manifest(root, corpus_ready)
    identity = code_identity()
    klass = {
        "native": NativePipeline,
        "routed": RoutedPipeline,
        "stacked-native": StackedNativePipeline,
        "stacked-ocr": AuditedStackedRoutedPipeline,
        "robust-native": RobustNativePipeline,
        "robust-ocr": RobustAuditedRoutedPipeline,
    }[pipeline]
    version = _manifest(
        profile,
        ROOT,
        pipeline_version=klass.pipeline_version,
        stacked=pipeline in {"stacked-native", "stacked-ocr", "robust-native", "robust-ocr"},
        audit=audit,
        robust=pipeline.startswith("robust-"),
    )
    output = new_root(output, (root,))
    hashes = {}
    for name, data in [
        ("public-manifest.json", payload),
        ("configuration.json", profile.model_dump_json().encode()),
        ("versions.json", version.model_dump_json().encode()),
    ]:
        write_file(output, name, data, hashes)
    engine = journal_engine(output / "journal.sqlite")
    try:
        config = Config(str(ROOT / "alembic.ini"))
        with engine.begin() as connection:
            config.attributes["connection"] = connection
            command.upgrade(config, "0001_extract_journal")
    finally:
        engine.dispose()
    with ArtifactStore(output / "artifacts", create=True):
        pass
    stopped = cancelled if cancelled is not None else threading.Event()
    predictions = []
    outcomes = []
    exit_code = 0
    methods = Counter()
    with Workbench(output / "journal.sqlite", output / "artifacts", (profile,)) as service:
        if pipeline != "native":
            service.pipeline = (
                klass(service.journal, service.files, audit=audit)
                if audit is not None
                else klass(service.journal, service.files)
            )
        for record in manifest["records"]:
            case_id = record["record_id"]
            prefix = f"cases/{case_id}"
            if stopped.is_set():
                outcomes.append(
                    {"case_id": case_id, "state": "not_executed", "prediction_retained": False}
                )
                exit_code = 130
                continue
            origin = time.monotonic()
            document_id = None
            attempt_id = None
            try:
                source = record["source"]
                data = checked_file(
                    root, source["path"], source["sha256"], profile.limits.max_upload_bytes
                )
                ingestion = service.ingest((data,), Path(source["path"]).name)
                document_id = ingestion.document.document_id
                write_file(
                    output, prefix + "/ingestion.json", ingestion.model_dump_json().encode(), hashes
                )

                def started(attempt, case_prefix=prefix):
                    nonlocal attempt_id
                    attempt_id = attempt.attempt_id
                    write_file(
                        output,
                        case_prefix + "/started.json",
                        attempt.model_dump_json().encode(),
                        hashes,
                    )

                result = service.process(
                    document_id, profile, on_started=started, cancelled=stopped
                )
                attempt = result.attempt
                attempt_id = attempt.attempt_id
                if (
                    attempt.state not in {"succeeded", "failed", "interrupted"}
                    or attempt.version_manifest != version
                ):
                    raise BaselineError("terminal_pipeline_identity_mismatch")
                snapshot = service.inspect_attempt(attempt.attempt_id)
                if snapshot["candidate"] != (
                    result.candidate.model_dump(mode="json") if result.candidate else None
                ):
                    raise BaselineError("persisted_candidate_mismatch")
                for artifact_id in snapshot["artifact_ids"]:
                    from uuid import UUID

                    a = service.journal.artifact_for_attempt(attempt.attempt_id, UUID(artifact_id))
                    if a is None:
                        raise BaselineError("missing_attempt_artifact")
                    service.files.read_bytes(
                        a.artifact_id, lookup=service.journal.get_artifact, max_bytes=a.byte_count
                    )
                write_file(
                    output, prefix + "/pipeline.json", result.model_dump_json().encode(), hashes
                )
                write_file(output, prefix + "/inspection.json", encoded(snapshot), hashes)
                methods.update(p.method or "unobserved" for p in result.observations)
                prediction = SavedPrediction(
                    case_id=case_id,
                    source_sha256=source["sha256"],
                    configuration_sha256=profile.configuration_sha256,
                    code_identity=identity,
                    mode="rules",
                    execution_kind="real_adapter",
                    document_id=document_id,
                    attempt_id=attempt.attempt_id,
                    state=attempt.state,
                    candidate=result.candidate,
                    error=attempt.reason,
                    duration=time.monotonic() - origin,
                    usage=Usage(input_tokens=None, output_tokens=None),
                    trace_artifact_ids=tuple(
                        a.artifact_id for a in result.artifacts if a.kind.startswith("trace")
                    ),
                    version_manifest=attempt.version_manifest,
                )
                predictions.append(prediction)
                outcomes.append(
                    {
                        "case_id": case_id,
                        "state": attempt.state,
                        "prediction_retained": True,
                        "error_code": attempt.reason.code if attempt.reason else None,
                    }
                )
                if attempt.state != "succeeded":
                    exit_code = max(1, exit_code)
            except Exception as error:
                safe = (
                    _failure(str(error), document_id, attempt_id)
                    if isinstance(error, BaselineError)
                    else safe_error(error).failure
                )
                write_file(output, prefix + "/error.json", safe.model_dump_json().encode(), hashes)
                if attempt_id is None:
                    safe = _failure(safe.code, document_id)
                    predictions.append(
                        SavedPrediction(
                            case_id=case_id,
                            source_sha256=record["source"]["sha256"],
                            configuration_sha256=profile.configuration_sha256,
                            code_identity=identity,
                            mode="rules",
                            execution_kind="real_adapter",
                            document_id=document_id,
                            attempt_id=None,
                            state="failed",
                            candidate=None,
                            error=safe,
                            duration=time.monotonic() - origin,
                            usage=Usage(input_tokens=None, output_tokens=None),
                            trace_artifact_ids=(),
                            version_manifest=version,
                        )
                    )
                outcomes.append(
                    {
                        "case_id": case_id,
                        "state": "execution_error",
                        "prediction_retained": attempt_id is None,
                        "error_code": safe.code,
                    }
                )
                exit_code = max(1, exit_code)
    if stopped.is_set():
        exit_code = 130
    write_file(
        output,
        "predictions.json",
        encoded([p.model_dump(mode="json") for p in predictions]),
        hashes,
    )
    write_file(output, "outcomes.json", encoded(outcomes), hashes)
    seen = {p.case_id for p in predictions}
    receipt = finish(
        output,
        dict(
            version="extract-development-batch-v1",
            batch_id=str(uuid4()),
            corpus_manifest_sha256=corpus_ready,
            intended_case_count=80,
            smoke_case_count=10,
            code_identity=identity,
            configuration_sha256=profile.configuration_sha256,
            pipeline=pipeline,
            pipeline_id=version.pipeline_id,
            execution_kind="real_adapter",
            prediction_count=len(predictions),
            execution_complete=len(predictions) == 80 and not stopped.is_set(),
            cancelled=stopped.is_set(),
            unpredicted_case_ids=[x for x in CASE_IDS if x not in seen],
            extraction_exit_code=exit_code,
            page_method_counts=dict(methods),
            resources={"peak_memory": None},
            usage={"input_tokens": None, "output_tokens": None},
            expectations_visual_audit="not_attested",
            protected_preparation="deferred_unverified",
            semantic_evidence_support=None,
            quality_gate="not_assessed",
            **_identities(),
        ),
        hashes,
    )
    return receipt, exit_code


def _pack(run, ready):
    raw = read_file(run, "READY.json", 2_000_000)
    if digest(raw) != ready:
        raise BaselineError("run_ready_mismatch")
    receipt = json.loads(raw)
    files = receipt.get("files")
    if not isinstance(files, dict) or not 1 <= len(files) <= 1000:
        raise BaselineError("invalid_run_pack")
    for name, sha in files.items():
        checked_file(run, name, sha)
    return receipt


def _member(root, receipt, name):
    if name not in receipt["files"]:
        raise BaselineError("missing_run_member")
    return checked_file(root, name, receipt["files"][name])


def load_batch(root, run, *, corpus_ready, run_ready):
    manifest, payload = development_manifest(root, corpus_ready)
    receipt = _pack(run, run_ready)
    if (
        receipt["version"] != "extract-development-batch-v1"
        or receipt["corpus_manifest_sha256"] != corpus_ready
        or receipt["intended_case_count"] != 80
        or receipt["smoke_case_count"] != 10
        or _member(run, receipt, "public-manifest.json") != payload
    ):
        raise BaselineError("run_corpus_mismatch")
    profile = ProcessingProfile.model_validate_json(_member(run, receipt, "configuration.json"))
    version = VersionManifest.model_validate_json(_member(run, receipt, "versions.json"))
    if (
        profile.mode != "rules"
        or profile.configuration_sha256 != receipt["configuration_sha256"]
        or version.pipeline_id != receipt["pipeline_id"]
    ):
        raise BaselineError("profile_pipeline_mismatch")
    predictions = TypeAdapter(tuple[SavedPrediction, ...]).validate_json(
        _member(run, receipt, "predictions.json")
    )
    records = {r["record_id"]: r for r in manifest["records"]}
    seen = set()
    for p in predictions:
        if (
            p.case_id in seen
            or p.case_id not in records
            or p.source_sha256 != records[p.case_id]["source"]["sha256"]
            or p.configuration_sha256 != profile.configuration_sha256
            or p.code_identity != receipt["code_identity"]
            or p.mode != "rules"
            or p.execution_kind != receipt["execution_kind"]
            or p.version_manifest != version
        ):
            raise BaselineError("prediction_join_mismatch")
        seen.add(p.case_id)
        if p.attempt_id is not None:
            ingestion = IngestionResult.model_validate_json(
                _member(run, receipt, f"cases/{p.case_id}/ingestion.json")
            )
            result = PipelineRun.model_validate_json(
                _member(run, receipt, f"cases/{p.case_id}/pipeline.json")
            )
            if (
                ingestion.document.document_id != p.document_id
                or ingestion.source.content_sha256 != p.source_sha256
                or result.attempt.document_id != p.document_id
                or result.attempt.attempt_id != p.attempt_id
                or result.attempt.state != p.state
                or result.candidate != p.candidate
                or result.attempt.version_manifest != p.version_manifest
                or result.attempt.reason != p.error
            ):
                raise BaselineError("pipeline_prediction_mismatch")
            original = checked_file(
                run / "artifacts",
                f"objects/{ingestion.source.artifact_id.hex}/data",
                p.source_sha256,
                20_000_000,
            )
            if len(original) != ingestion.source.byte_count:
                raise BaselineError("saved_original_size_mismatch")
            for a in result.artifacts:
                if a.internal_locator != f"objects/{a.artifact_id.hex}/data":
                    raise BaselineError("unsafe_artifact_locator")
                data = checked_file(run / "artifacts", a.internal_locator, a.content_sha256)
                if len(data) != a.byte_count:
                    raise BaselineError("artifact_size_mismatch")
    outcomes = json.loads(_member(run, receipt, "outcomes.json"))
    if (
        tuple(x["case_id"] for x in outcomes) != CASE_IDS
        or receipt["prediction_count"] != len(predictions)
        or receipt["unpredicted_case_ids"] != [x for x in CASE_IDS if x not in seen]
        or receipt["execution_complete"] != (len(predictions) == 80 and not receipt["cancelled"])
        or any(x["prediction_retained"] != (x["case_id"] in seen) for x in outcomes)
    ):
        raise BaselineError("complete_denominator_mismatch")
    return manifest, receipt, predictions, profile


def prepare_development(root, run, output, *, corpus_ready, run_ready, expected_configuration=None):
    """Separate learner-side expectation consumer; no visual-certification claim."""
    manifest, receipt, predictions, profile = load_batch(
        root, run, corpus_ready=corpus_ready, run_ready=run_ready
    )
    if (
        expected_configuration is not None
        and expected_configuration != profile.configuration_sha256
    ):
        raise BaselineError("evaluation_profile_mismatch")
    if (
        receipt["scorer_sha256"] != _identities()["scorer_sha256"]
        or receipt["scorer_version"] != SCORER_VERSION
    ):
        raise BaselineError("frozen_scorer_mismatch")
    cases = []
    labels = {}
    provenance = []
    for record in manifest["records"]:
        identity = record["record_id"]
        original = checked_file(
            root, f"private-labels/{identity}.json", record["observable_labels_sha256"]
        )
        label = project_label(original, identity, record["source"]["sha256"])
        if label.document_type != record["document_type"]:
            raise BaselineError("label_type_mismatch")
        projected = encoded(label.model_dump(mode="json"))
        sha = digest(projected)
        labels[sha] = projected
        provenance.append(
            {
                "case_id": identity,
                "original_label_sha256": digest(original),
                "projected_label_sha256": sha,
            }
        )
        cases.append(
            ExpectedCase(
                case_id=identity,
                source_sha256=record["source"]["sha256"],
                family=record["family"],
                source_kind="native" if record["source_format"] == "native_pdf" else "scanned",
                smoke=identity in manifest["smoke_record_ids"],
                label_version=LABEL_VERSION,
                label_sha256=sha,
                expected=label,
            )
        )
    dataset = ScoreDataset(
        dataset_sha256=digest(encoded([x.model_dump(mode="json") for x in cases])),
        cases=tuple(cases),
    )
    data = encoded(dataset.model_dump(mode="json"))
    raw_predictions = _member(run, receipt, "predictions.json")
    evaluation_manifest = SavedEvaluationManifest(
        version="extract-saved-eval-v1",
        dataset_file_sha256=digest(data),
        predictions_file_sha256=digest(raw_predictions),
        configuration_sha256=profile.configuration_sha256,
        code_identity=receipt["code_identity"],
        mode="rules",
        expected_errors={},
    )
    output = new_root(output, (root, run))
    hashes = {}
    for name, raw in [
        ("dataset.json", data),
        ("predictions.json", raw_predictions),
        ("manifest.json", evaluation_manifest.model_dump_json().encode()),
    ]:
        write_file(output, name, raw, hashes)
    for sha, raw in labels.items():
        write_file(output, f"labels/{sha}.json", raw, hashes)
    write_file(
        output,
        "projection.json",
        encoded(
            {
                "version": "extract-development-projection-v1",
                "labels": provenance,
                "corpus_manifest_sha256": corpus_ready,
                "source_run_ready_sha256": run_ready,
                "initial_record_ids": list(CASE_IDS[:12]),
                "smoke_record_ids": manifest["smoke_record_ids"],
                "projection_code_sha256": digest(
                    (ROOT / "src/extraction_workbench/baseline.py").read_bytes()
                ),
                "access_limit": "procedural development-only; OS isolation unverified",
                "expectations_visual_audit": "not_attested",
            }
        ),
        hashes,
    )
    return finish(
        output,
        dict(
            version="extract-development-prepared-v1",
            case_count=80,
            smoke_case_count=10,
            prediction_count=len(predictions),
            dataset_sha256=dataset.dataset_sha256,
            source_run_ready_sha256=run_ready,
            unpredicted_case_ids=receipt["unpredicted_case_ids"],
            expectations_visual_audit="not_attested",
            protected_preparation="deferred_unverified",
            quality_gate="not_assessed",
            **_identities(),
        ),
        hashes,
    )


def queue_fields(candidate, resolver=None):
    """Proposed values and source evidence only; mechanical membership is not a semantic verdict."""
    fields = [
        (
            "document_type",
            candidate.document_type,
            "extracted",
            None,
            candidate.document_type_evidence,
        )
    ]
    fields.extend(
        (
            role,
            getattr(candidate, role).value,
            getattr(candidate, role).status,
            getattr(candidate, role).raw_text,
            getattr(candidate, role).evidence,
        )
        for role in (
            "vendor_name",
            "document_number",
            "document_date",
            "currency",
            "printed_subtotal",
            "printed_tax",
            "printed_total",
        )
    )
    for index, row in enumerate(candidate.line_items):
        fields.extend(
            (
                f"line_items.{index}.{role}",
                getattr(row, role).value,
                getattr(row, role).status,
                getattr(row, role).raw_text,
                getattr(row, role).evidence,
            )
            for role in ("description", "quantity", "unit_price", "printed_line_total")
        )
    result = []
    for role, value, status, raw, refs in fields:
        resolved = []
        membership = None if resolver is None else True
        if resolver is not None:
            for ref in refs:
                try:
                    resolved.append(resolver.resolve(ref).model_dump(mode="json"))
                except ValueError:
                    membership = False
        item = {
            "field_path": role,
            "value": value,
            "status": status,
            "raw_text": raw,
            "evidence": [r.model_dump(mode="json") for r in refs],
            "resolved_evidence": resolved,
            "mechanical_membership": membership,
            "semantic_support": "not_assessed",
        }
        item["item_id"] = digest(encoded({"attempt_id": str(candidate.attempt_id), **item}))
        result.append(item)
    return result


def audit_queue(root, run, output, *, corpus_ready, run_ready):
    manifest, receipt, predictions, _ = load_batch(
        root, run, corpus_ready=corpus_ready, run_ready=run_ready
    )
    output = new_root(output, (root, run))
    hashes = {}
    items = []
    articles = []
    by_id = {p.case_id: p for p in predictions}
    for record in manifest["records"]:
        identity = record["record_id"]
        prediction = by_id.get(identity)
        state = prediction.state if prediction else "unpredicted"
        candidate = prediction.candidate if prediction else None
        page_html = []
        for preview in record["previews"]:
            data = checked_file(root, preview["path"], preview["sha256"], c.MAX_ARTIFACT)
            path = f"previews/{identity}-{preview['page_number']}.png"
            write_file(output, path, data, hashes)
            page_html.append(f'<img src="{path}" alt="{identity} page {preview["page_number"]}">')
        proposed = []
        if candidate is not None:
            ingestion = IngestionResult.model_validate_json(
                _member(run, receipt, f"cases/{identity}/ingestion.json")
            )
            pipeline = PipelineRun.model_validate_json(
                _member(run, receipt, f"cases/{identity}/pipeline.json")
            )
            resolver = EvidenceResolver(
                ingestion.source, ingestion.document, pipeline.attempt, pipeline.observations
            )
            proposed = queue_fields(candidate, resolver)
            for item in proposed:
                item.update(
                    case_id=identity,
                    source_sha256=prediction.source_sha256,
                    attempt_id=str(prediction.attempt_id),
                )
            items.extend(proposed)
            if len(items) > 20_000 or len(encoded(items)) > 20_000_000:
                raise BaselineError("semantic_queue_limit_exceeded")
        shown = html.escape(json.dumps(proposed, indent=2, ensure_ascii=False))
        error = html.escape(prediction.error.code if prediction and prediction.error else "")
        articles.append(
            f"<article><h2>{identity}: {state}</h2><p>{error}</p>"
            + "".join(page_html)
            + f"<pre>{shown}</pre></article>"
        )
    queue = {
        "version": "extract-development-audit-queue-v1",
        "corpus_manifest_sha256": corpus_ready,
        "run_ready_sha256": run_ready,
        "intended_case_count": 80,
        "items": items,
        "failed_case_ids": [
            identity
            for identity in CASE_IDS
            if identity not in by_id or by_id[identity].state != "succeeded"
        ],
        "semantic_support": "not_assessed",
    }
    write_file(output, "queue.json", encoded(queue), hashes)
    write_file(
        output,
        "review-template.json",
        encoded(
            {
                "version": "extract-development-semantic-review-v1",
                "queue_sha256": digest(encoded(queue)),
                "reviewer": None,
                "decisions": [
                    {"item_id": i["item_id"], "verdict": "not_assessed", "note": ""} for i in items
                ],
            }
        ),
        hashes,
    )
    page = (
        '<!doctype html><html lang="en"><meta charset="utf-8">'
        '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; '
        "img-src 'self'; style-src 'unsafe-inline'\">"
        "<title>Development semantic evidence audit</title>"
        "<style>body{font:16px system-ui;margin:24px}img{width:480px;max-width:100%}"
        "pre{white-space:pre-wrap}article{border-top:2px solid #888}</style>"
        "<h1>Proposed values and original sources</h1><p>Independent labels are absent. "
        "Mechanical membership does not prove semantic support. All fields begin not_assessed.</p>"
        + "".join(articles)
        + "</html>"
    )
    write_file(output, "index.html", page.encode(), hashes)
    return finish(
        output,
        dict(
            version="extract-development-audit-v1",
            case_count=80,
            item_count=len(items),
            semantic_support="not_assessed",
            quality_gate="not_assessed",
            **_identities(),
        ),
        hashes,
    )


def semantic_summary(queue, review):
    if (
        queue.get("version") != "extract-development-audit-queue-v1"
        or set(review) != {"version", "queue_sha256", "reviewer", "decisions"}
        or review["version"] != "extract-development-semantic-review-v1"
        or review["queue_sha256"] != digest(encoded(queue))
        or not isinstance(review["reviewer"], str)
        or not review["reviewer"].strip()
    ):
        raise BaselineError("invalid_semantic_review")
    expected = {i["item_id"]: i for i in queue["items"]}
    seen = set()
    counts = Counter()
    for decision in review["decisions"]:
        if (
            set(decision) != {"item_id", "verdict", "note"}
            or decision["item_id"] not in expected
            or decision["item_id"] in seen
            or decision["verdict"] not in {"supported", "unsupported", "not_assessed"}
            or not isinstance(decision["note"], str)
            or len(decision["note"]) > 1000
            or (decision["verdict"] == "unsupported" and not decision["note"].strip())
            or (
                decision["verdict"] == "supported"
                and expected[decision["item_id"]]["mechanical_membership"] is not True
            )
        ):
            raise BaselineError("invalid_semantic_decision")
        seen.add(decision["item_id"])
        counts[decision["verdict"]] += 1
    if seen != expected.keys() or len(expected) != len(queue["items"]):
        raise BaselineError("incomplete_semantic_coverage")
    assessed = counts["supported"] + counts["unsupported"]
    return {
        "item_count": len(expected),
        "supported": counts["supported"],
        "unsupported": counts["unsupported"],
        "unassessed": counts["not_assessed"],
        "assessed": assessed,
        "supported_rate": counts["supported"] / assessed if assessed else None,
        "semantic_support": "reviewed"
        if expected and not counts["not_assessed"]
        else "not_assessed",
        "failed_case_count": len(queue["failed_case_ids"]),
        "quality_gate": "not_assessed",
    }


def record_semantic_review(audit, review_path, output, *, audit_ready):
    receipt = _pack(audit, audit_ready)
    queue = json.loads(_member(audit, receipt, "queue.json"))
    raw = read_file(review_path.parent, review_path.name, 2_000_000)
    summary = semantic_summary(queue, json.loads(raw))
    output = new_root(output, (audit, review_path))
    hashes = {}
    write_file(output, "review.json", raw, hashes)
    write_file(output, "summary.json", encoded(summary), hashes)
    return finish(
        output,
        dict(
            version="extract-development-semantic-result-v1",
            audit_ready_sha256=audit_ready,
            review_sha256=digest(raw),
            **summary,
            **_identities(),
        ),
        hashes,
    )


def run_report(inputs, profile, split, output):
    """Frozen CLI in a separate process; all stderr/stdout/actual exits are retained."""
    output = new_root(output, (inputs,))
    hashes = {}
    argv = [
        "eval",
        "--input",
        str(inputs),
        "--config",
        str(profile),
        "--split",
        split,
        "--output",
        str(output / "report"),
    ]
    try:
        proc = subprocess.run(
            [sys.executable, "-m", "extraction_workbench.cli", *argv],
            cwd=ROOT,
            capture_output=True,
            timeout=120,
            check=False,
        )
    except subprocess.TimeoutExpired as error:
        proc = SimpleNamespace(
            stdout=error.stdout or b"", stderr=error.stderr or b"", returncode=124
        )
    write_file(output, "stdout.txt", proc.stdout, hashes)
    write_file(output, "stderr.txt", proc.stderr, hashes)
    write_file(
        output,
        "command.json",
        encoded({"argv": argv, "actual_exit": proc.returncode, "timeout_seconds": 120}),
        hashes,
    )
    if (output / "report/READY.json").exists():
        for p in sorted((output / "report").rglob("*")):
            if p.is_file():
                hashes[str(p.relative_to(output))] = digest(p.read_bytes())
    finish(
        output,
        dict(
            version="extract-development-command-v1",
            actual_exit=proc.returncode,
            report_published="report/READY.json" in hashes,
            quality_gate="not_assessed",
            **_identities(),
        ),
        hashes,
    )
    return proc.returncode


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("preflight", "extract", "prepare", "audit-queue"):
        p = sub.add_parser(name)
        p.add_argument("--corpus", type=Path, required=True)
        p.add_argument("--corpus-ready", required=True)
        if name != "preflight":
            p.add_argument("--output", type=Path, required=True)
        if name in {"extract", "prepare"}:
            p.add_argument("--config", type=Path, required=True)
        if name == "extract":
            p.add_argument(
                "--pipeline",
                choices=(
                    "native",
                    "routed",
                    "stacked-native",
                    "stacked-ocr",
                    "robust-native",
                    "robust-ocr",
                ),
                default="native",
            )
            p.add_argument("--ocr-audit", type=Path)
            p.add_argument("--ocr-review", type=Path)
            p.add_argument("--ocr-review-sha256")
        if name in {"prepare", "audit-queue"}:
            p.add_argument("--run", type=Path, required=True)
            p.add_argument("--run-ready", required=True)
    p = sub.add_parser("eval")
    p.add_argument("--input", type=Path, required=True)
    p.add_argument("--config", type=Path, required=True)
    p.add_argument("--split", choices=("dev", "smoke"), required=True)
    p.add_argument("--output", type=Path, required=True)
    p = sub.add_parser("semantic-review")
    p.add_argument("--audit", type=Path, required=True)
    p.add_argument("--audit-ready", required=True)
    p.add_argument("--review", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "preflight":
            manifest, _ = development_manifest(args.corpus, args.corpus_ready)
            print(
                json.dumps(
                    {
                        "case_count": 80,
                        "smoke_case_count": 10,
                        "source_count": len(manifest["records"]),
                        "protected_preparation": "deferred_unverified",
                        "quality_gate": "not_assessed",
                    }
                )
            )
            return 0
        if not args.output.absolute().resolve().is_relative_to((ROOT / "var").resolve()):
            raise BaselineError("output_must_be_under_project_var")
        status = 0
        if args.command == "extract":
            audit = None
            if args.pipeline in {"stacked-ocr", "robust-ocr"}:
                from extraction_workbench.audit_gate import load_audit

                if not all((args.ocr_audit, args.ocr_review, args.ocr_review_sha256)):
                    raise BaselineError("explicit_ocr_audit_required")
                audit = load_audit(
                    args.ocr_audit,
                    args.ocr_review,
                    load_profile(args.config),
                    expected_review_sha256=args.ocr_review_sha256,
                )
            elif any((args.ocr_audit, args.ocr_review, args.ocr_review_sha256)):
                raise BaselineError("explicit_ocr_audit_required")
            stopped = threading.Event()
            old = signal.signal(signal.SIGINT, lambda *_: stopped.set())
            try:
                result, status = extract_development(
                    args.corpus,
                    args.output,
                    load_profile(args.config),
                    corpus_ready=args.corpus_ready,
                    pipeline=args.pipeline,
                    cancelled=stopped,
                    **({"audit": audit} if audit is not None else {}),
                )
            finally:
                signal.signal(signal.SIGINT, old)
        elif args.command == "prepare":
            result = prepare_development(
                args.corpus,
                args.run,
                args.output,
                corpus_ready=args.corpus_ready,
                run_ready=args.run_ready,
                expected_configuration=load_profile(args.config).configuration_sha256,
            )
            if result["source_run_ready_sha256"] != args.run_ready:
                raise BaselineError("preparation_run_mismatch")
        elif args.command == "audit-queue":
            result = audit_queue(
                args.corpus,
                args.run,
                args.output,
                corpus_ready=args.corpus_ready,
                run_ready=args.run_ready,
            )
        elif args.command == "semantic-review":
            result = record_semantic_review(
                args.audit, args.review, args.output, audit_ready=args.audit_ready
            )
        else:
            status = run_report(args.input, args.config, args.split, args.output)
            result = {}
        summary = {
            k: result[k]
            for k in (
                "intended_case_count",
                "prediction_count",
                "execution_complete",
                "case_count",
                "smoke_case_count",
                "item_count",
            )
            if k in result
        }
        print(
            json.dumps(
                {
                    "output": str(args.output),
                    "actual_exit": status,
                    "quality_gate": "not_assessed",
                    **summary,
                },
                sort_keys=True,
            )
        )
        return status
    except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError) as error:
        print(
            str(error)
            if isinstance(error, (BaselineError, c.CorpusError))
            else "development_operation_failed",
            file=sys.stderr,
        )
        return 1


@pytest.fixture(scope="module")
def generated(tmp_path_factory):
    root = tmp_path_factory.mktemp("t037-software-controls")
    initial = root / "initial"
    fixtures.generate(ROOT / "configs/fixtures-initial.toml", initial)
    output = root / "development"
    c.generate_development(
        ROOT / "configs/fixtures-full-dev.toml",
        initial,
        output,
        reference=ROOT / "data/manifests/extract-initial.json",
    )
    return output, (output / "READY").read_text().strip()


def test_all_80_source_contract_and_baseline_lineage(generated):
    manifest, raw = development_manifest(*generated)
    assert len(manifest["records"]) == 80
    assert digest(raw) == generated[1]
    assert manifest["smoke_record_ids"] == list(CASE_IDS[:10])
    assert sum(r["source_format"] == "native_pdf" for r in manifest["records"]) == 40


def test_empty_semantic_queue_does_not_create_perfect_support():
    queue = {
        "version": "extract-development-audit-queue-v1",
        "items": [],
        "failed_case_ids": list(CASE_IDS),
    }
    review = {
        "version": "extract-development-semantic-review-v1",
        "queue_sha256": digest(encoded(queue)),
        "reviewer": "software-control",
        "decisions": [],
    }
    result = semantic_summary(queue, review)
    assert result["supported_rate"] is None
    assert result["semantic_support"] == "not_assessed"


class RejectingWorkbench:
    """Fabricated ingestion failures; no runtime extraction or provider evidence."""

    def __init__(self, *args, **kwargs):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def ingest(self, *args):
        raise RuntimeError("fabricated failure")


@pytest.fixture
def failed_run(tmp_path, generated, monkeypatch):
    module = sys.modules[__name__]
    monkeypatch.setattr(module, "Workbench", RejectingWorkbench)
    monkeypatch.setattr(module, "code_identity", lambda: "software-control-code")
    profile = load_profile(ROOT / "configs/extract-rules.toml")
    out = tmp_path / "run"
    receipt, exit_code = extract_development(generated[0], out, profile, corpus_ready=generated[1])
    assert exit_code == 1 and receipt["prediction_count"] == 80
    return out, digest((out / "READY.json").read_bytes()), receipt, profile


def test_failures_are_complete_and_sources_never_read_labels(generated, tmp_path, monkeypatch):
    module = sys.modules[__name__]
    reads = []
    original = checked_file

    def observed(root, name, *args):
        reads.append(name)
        assert not name.startswith("private-labels/")
        return original(root, name, *args)

    monkeypatch.setattr(module, "checked_file", observed)
    monkeypatch.setattr(module, "Workbench", RejectingWorkbench)
    monkeypatch.setattr(module, "code_identity", lambda: "software-control")
    result, status = extract_development(
        generated[0],
        tmp_path / "run",
        load_profile(ROOT / "configs/extract-rules.toml"),
        corpus_ready=generated[1],
    )
    assert status == 1 and result["execution_complete"]
    assert result["unpredicted_case_ids"] == [] and result["prediction_count"] == 80
    assert result["usage"] == {"input_tokens": None, "output_tokens": None}
    assert result["protected_preparation"] == "deferred_unverified"
    assert result["expectations_visual_audit"] == "not_attested"
    assert len(reads) == 160  # All 80 preflight and per-case source bytes, no expectations.


def test_preparation_preserves_all_denominators_and_predictions(generated, failed_run, tmp_path):
    run, sha, receipt, profile = failed_run
    out = tmp_path / "prepared"
    result = prepare_development(
        generated[0],
        run,
        out,
        corpus_ready=generated[1],
        run_ready=sha,
        expected_configuration=profile.configuration_sha256,
    )
    dataset = ScoreDataset.model_validate_json((out / "dataset.json").read_bytes())
    assert len(dataset.cases) == 80 and sum(x.smoke for x in dataset.cases) == 10
    assert [x.case_id for x in dataset.cases] == list(CASE_IDS)
    assert (out / "predictions.json").read_bytes() == (run / "predictions.json").read_bytes()
    assert result["expectations_visual_audit"] == "not_attested"
    projection = json.loads((out / "projection.json").read_text())
    for r, p in zip(
        json.loads((generated[0] / "manifest.json").read_text())["records"],
        projection["labels"],
        strict=True,
    ):
        assert r["observable_labels_sha256"] == p["original_label_sha256"]
    assert result["quality_gate"] == "not_assessed" and receipt["quality_gate"] == "not_assessed"
    for name, hash_value in result["files"].items():
        assert digest((out / name).read_bytes()) == hash_value


@pytest.mark.parametrize("which", ["corpus", "run", "profile"])
def test_wrong_pinned_inputs_fail_before_output(generated, failed_run, tmp_path, which):
    run, sha, _, profile = failed_run
    with pytest.raises((BaselineError, c.CorpusError)):
        prepare_development(
            generated[0],
            run,
            tmp_path / "bad",
            corpus_ready="0" * 64 if which == "corpus" else generated[1],
            run_ready="0" * 64 if which == "run" else sha,
            expected_configuration="0" * 64 if which == "profile" else profile.configuration_sha256,
        )
    assert not (tmp_path / "bad").exists()


@pytest.mark.parametrize(
    "change",
    ["duplicate", "foreign", "source", "configuration", "code", "mode", "kind", "missing_count"],
)
def test_rehashed_prediction_or_count_mismatch_is_rejected(generated, failed_run, tmp_path, change):
    run, _, _, _ = failed_run
    receipt = json.loads((run / "READY.json").read_text())
    predictions = json.loads((run / "predictions.json").read_text())
    if change == "duplicate":
        predictions[1] = predictions[0]
    elif change == "foreign":
        predictions[0]["case_id"] = "outside-case"
    elif change == "source":
        predictions[0]["source_sha256"] = "0" * 64
    elif change == "configuration":
        predictions[0]["configuration_sha256"] = "0" * 64
    elif change == "code":
        predictions[0]["code_identity"] = "foreign-code"
    elif change == "mode":
        predictions[0]["mode"] = "model"
    elif change == "kind":
        predictions[0]["execution_kind"] = "simulated"
    else:
        receipt["prediction_count"] = 79
    path = run / "predictions.json"
    path.chmod(0o600)
    path.write_bytes(encoded(predictions))
    receipt["files"]["predictions.json"] = digest(path.read_bytes())
    ready = run / "READY.json"
    ready.chmod(0o600)
    ready.write_bytes(encoded(receipt))
    with pytest.raises(ValueError):
        load_batch(
            generated[0], run, corpus_ready=generated[1], run_ready=digest(ready.read_bytes())
        )


@pytest.mark.parametrize("change", ["source", "manifest", "symlink"])
def test_changed_corpus_cannot_start_runtime(generated, tmp_path, change):
    import shutil

    root = tmp_path / "changed"
    shutil.copytree(generated[0], root)
    manifest = json.loads((root / "manifest.json").read_text())
    r = manifest["records"][12]
    if change == "source":
        (root / r["source"]["path"]).write_bytes(b"wrong")
    elif change == "symlink":
        path = root / r["source"]["path"]
        path.unlink()
        path.symlink_to(generated[0] / r["source"]["path"])
    else:
        manifest["records"].pop()
        (root / "manifest.json").write_bytes(fixtures._json(manifest))
    with pytest.raises(ValueError):
        extract_development(
            root,
            tmp_path / "not-created",
            load_profile(ROOT / "configs/extract-rules.toml"),
            corpus_ready=generated[1],
        )
    assert not (tmp_path / "not-created").exists()


def test_cancel_before_run_retains_eighty_unexecuted_outcomes(generated, tmp_path, monkeypatch):
    module = sys.modules[__name__]
    monkeypatch.setattr(module, "Workbench", RejectingWorkbench)
    monkeypatch.setattr(module, "code_identity", lambda: "software-control")
    stopped = threading.Event()
    stopped.set()
    result, status = extract_development(
        generated[0],
        tmp_path / "cancelled",
        load_profile(ROOT / "configs/extract-rules.toml"),
        corpus_ready=generated[1],
        cancelled=stopped,
    )
    assert status == 130 and result["prediction_count"] == 0 and not result["execution_complete"]
    assert result["unpredicted_case_ids"] == list(CASE_IDS)
    assert len(json.loads((tmp_path / "cancelled/outcomes.json").read_text())) == 80


def test_unknown_publication_does_not_fabricate_a_terminal_prediction(
    generated, tmp_path, monkeypatch
):
    class Unknown(RejectingWorkbench):
        def ingest(self, *args):
            self.document_id = uuid4()
            return SimpleNamespace(
                document=SimpleNamespace(document_id=self.document_id), model_dump_json=lambda: "{}"
            )

        def process(self, *args, on_started, **kwargs):
            if not hasattr(self, "called"):
                self.called = True
                on_started(SimpleNamespace(attempt_id=uuid4(), model_dump_json=lambda: "{}"))
            raise RuntimeError("fabricated unknown publication")

    module = sys.modules[__name__]
    monkeypatch.setattr(module, "Workbench", Unknown)
    monkeypatch.setattr(module, "code_identity", lambda: "software-control")
    result, status = extract_development(
        generated[0],
        tmp_path / "unknown",
        load_profile(ROOT / "configs/extract-rules.toml"),
        corpus_ready=generated[1],
    )
    assert status == 1 and result["prediction_count"] == 79 and not result["execution_complete"]
    assert result["unpredicted_case_ids"] == ["dev-001"]
    _, _, predictions, _ = load_batch(
        generated[0],
        tmp_path / "unknown",
        corpus_ready=generated[1],
        run_ready=digest((tmp_path / "unknown/READY.json").read_bytes()),
    )
    assert len(predictions) == 79


def test_frozen_report_scores_all80_and_original_smoke(generated, failed_run, tmp_path):
    run, sha, _, _ = failed_run
    prepared = tmp_path / "prepared"
    prepare_development(generated[0], run, prepared, corpus_ready=generated[1], run_ready=sha)
    for split, size in [("dev", 80), ("smoke", 10)]:
        output = tmp_path / f"report-{split}"
        status = run_report(prepared, ROOT / "configs/extract-rules.toml", split, output)
        assert status == 1
        receipt = json.loads((output / "READY.json").read_text())
        assert receipt["report_published"] and receipt["actual_exit"] == 1
        report_ready = json.loads((output / "report/READY.json").read_text())
        report = json.loads(
            (output / "report" / f"{report_ready['report_artifact_id']}.json").read_text()
        )
        assert len(report["cases"]) == size
        exact = next(x for x in report["run"]["counts"] if x["name"] == "exact_document")
        assert exact["correct"] == 0 and exact["denominator"] == size
        assert report["semantic_evidence_support"] is None


def test_empty_candidate_queue_is_source_only_and_not_semantic_success(
    generated, failed_run, tmp_path
):
    run, sha, _, _ = failed_run
    out = tmp_path / "audit"
    result = audit_queue(generated[0], run, out, corpus_ready=generated[1], run_ready=sha)
    assert result["item_count"] == 0 and result["semantic_support"] == "not_assessed"
    queue = json.loads((out / "queue.json").read_text())
    assert queue["failed_case_ids"] == list(CASE_IDS)
    body = (out / "index.html").read_text()
    assert body.count("<article>") == 80 and "private-labels/" not in body
    assert len(list((out / "previews").iterdir())) == 85
    template = json.loads((out / "review-template.json").read_text())
    assert template["reviewer"] is None


def synthetic_candidate():
    spec = importlib.util.spec_from_file_location(
        "t037_scoring_controls", ROOT / "tests/unit/test_scoring.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    case = module.case()
    return module.candidate(case, case.expected)


def review_case():
    items = queue_fields(synthetic_candidate())
    for item in items:
        item["mechanical_membership"] = True
    queue = {"version": "extract-development-audit-queue-v1", "items": items, "failed_case_ids": []}
    review = {
        "version": "extract-development-semantic-review-v1",
        "queue_sha256": digest(encoded(queue)),
        "reviewer": "software-control-reviewer",
        "decisions": [
            {"item_id": i["item_id"], "verdict": "not_assessed", "note": ""} for i in items
        ],
    }
    return queue, review


def test_valid_boxes_do_not_imply_semantic_support():
    queue, review = review_case()
    assert all(i["semantic_support"] == "not_assessed" for i in queue["items"])
    assert semantic_summary(queue, review)["supported_rate"] is None
    review["decisions"][0].update(
        verdict="unsupported",
        note="The source role disagrees although the reference is mechanically valid.",
    )
    result = semantic_summary(queue, review)
    assert (
        result["unsupported"] == 1
        and result["supported"] == 0
        and result["unassessed"] == len(queue["items"]) - 1
    )


@pytest.mark.parametrize(
    "change",
    [
        "hash",
        "reviewer",
        "missing",
        "duplicate",
        "foreign",
        "verdict",
        "extra",
        "empty_note",
        "membership",
    ],
)
def test_semantic_review_requires_explicit_complete_bound_decisions(change):
    queue, review = review_case()
    if change == "hash":
        review["queue_sha256"] = "0" * 64
    elif change == "reviewer":
        review["reviewer"] = None
    elif change == "missing":
        review["decisions"].pop()
    elif change == "duplicate":
        review["decisions"][1] = review["decisions"][0]
    elif change == "foreign":
        review["decisions"][0]["item_id"] = "0" * 64
    elif change == "verdict":
        review["decisions"][0]["verdict"] = "approved"
    elif change == "extra":
        review["automatic_approval"] = True
    elif change == "empty_note":
        review["decisions"][0]["verdict"] = "unsupported"
    else:
        queue["items"][0]["mechanical_membership"] = False
        review["queue_sha256"] = digest(encoded(queue))
        review["decisions"][0]["verdict"] = "supported"
    with pytest.raises(BaselineError):
        semantic_summary(queue, review)


def test_complete_semantic_decisions_do_not_grant_application_approval():
    queue, review = review_case()
    for d in review["decisions"]:
        d["verdict"] = "supported"
    result = semantic_summary(queue, review)
    assert result["supported_rate"] == 1.0 and result["quality_gate"] == "not_assessed"
    assert result["semantic_support"] == "reviewed"


def test_report_timeout_retains_observed_output(tmp_path, monkeypatch):
    def timeout(*args, **kwargs):
        raise subprocess.TimeoutExpired("fake command", 120, output=b"partial", stderr=b"timed out")

    monkeypatch.setattr(subprocess, "run", timeout)
    status = run_report(
        tmp_path / "absent-input", ROOT / "configs/extract-rules.toml", "dev", tmp_path / "result"
    )
    assert status == 124 and (tmp_path / "result/stdout.txt").read_bytes() == b"partial"
    assert json.loads((tmp_path / "result/READY.json").read_text())["actual_exit"] == 124


def test_reused_output_and_overlap_are_rejected(generated, failed_run, tmp_path):
    run, sha, _, _ = failed_run
    before = (run / "READY.json").read_bytes()
    with pytest.raises((FileExistsError, BaselineError)):
        prepare_development(generated[0], run, run, corpus_ready=generated[1], run_ready=sha)
    assert (run / "READY.json").read_bytes() == before


def test_owned_actual_native_control_cancels_after_one_attempt(generated, tmp_path, monkeypatch):
    stopped = threading.Event()
    real = Workbench

    class OneNative(real):
        def process(self, *args, **kwargs):
            try:
                return super().process(*args, **kwargs)
            finally:
                stopped.set()

    module = sys.modules[__name__]
    monkeypatch.setattr(module, "Workbench", OneNative)
    monkeypatch.setattr(module, "code_identity", lambda: "owned-synthetic-native-control")
    run = tmp_path / "native"
    result, status = extract_development(
        generated[0],
        run,
        load_profile(ROOT / "configs/extract-rules.toml"),
        corpus_ready=generated[1],
        cancelled=stopped,
    )
    assert status == 130 and result["prediction_count"] == 1
    pipeline = PipelineRun.model_validate_json((run / "cases/dev-001/pipeline.json").read_bytes())
    assert pipeline.workers and all(w.reaped for w in pipeline.workers)
    load_batch(
        generated[0],
        run,
        corpus_ready=generated[1],
        run_ready=digest((run / "READY.json").read_bytes()),
    )


def test_preflight_command_is_read_only(generated, capsys):
    assert main(["preflight", "--corpus", str(generated[0]), "--corpus-ready", generated[1]]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["case_count"] == 80 and result["protected_preparation"] == "deferred_unverified"


@pytest.mark.parametrize("selection", ["unknown_pipeline", "model_profile"])
def test_invalid_execution_selection_fails_before_corpus_access(tmp_path, selection):
    profile = load_profile(ROOT / "configs/extract-rules.toml")
    if selection == "model_profile":
        profile = profile.model_copy(update={"mode": "model"})
    with pytest.raises(BaselineError, match="explicit_rules_pipeline_required"):
        extract_development(
            tmp_path / "absent",
            tmp_path / "result",
            profile,
            corpus_ready="0" * 64,
            pipeline="wrong" if selection == "unknown_pipeline" else "native",
        )
    assert not (tmp_path / "result").exists()


def test_changed_independent_label_is_not_repaired(generated, failed_run, tmp_path):
    import shutil

    root = tmp_path / "copied"
    shutil.copytree(generated[0], root)
    (root / "private-labels/dev-013.json").write_bytes(b"{}")
    with pytest.raises(BaselineError):
        prepare_development(
            root,
            failed_run[0],
            tmp_path / "result",
            corpus_ready=generated[1],
            run_ready=failed_run[1],
        )
    assert not (tmp_path / "result").exists()


def test_explicit_routed_choice_cannot_silently_select_native(generated, tmp_path, monkeypatch):
    chosen = []
    version = RoutedPipeline.pipeline_version

    class SpyRouted:
        pipeline_version = version

        def __init__(self, *args):
            chosen.append("routed")

    class RoutedReject(RejectingWorkbench):
        def __init__(self, *args):
            self.journal = self.files = None

    module = sys.modules[__name__]
    monkeypatch.setattr(module, "Workbench", RoutedReject)
    monkeypatch.setattr(module, "RoutedPipeline", SpyRouted)
    monkeypatch.setattr(module, "code_identity", lambda: "software-control")
    result, status = extract_development(
        generated[0],
        tmp_path / "routed",
        load_profile(ROOT / "configs/extract-rules.toml"),
        corpus_ready=generated[1],
        pipeline="routed",
    )
    assert chosen == ["routed"] and status == 1 and result["pipeline"] == "routed"
    assert result["prediction_count"] == 80


def test_failed_final_publication_keeps_partial_without_ready(generated, tmp_path, monkeypatch):
    module = sys.modules[__name__]
    original = write_file
    monkeypatch.setattr(module, "Workbench", RejectingWorkbench)
    monkeypatch.setattr(module, "code_identity", lambda: "software-control")

    def fail(root, name, data, hashes):
        if name == "predictions.json":
            raise OSError("fabricated final publication fault")
        return original(root, name, data, hashes)

    monkeypatch.setattr(module, "write_file", fail)
    output = tmp_path / "partial"
    with pytest.raises(OSError):
        extract_development(
            generated[0],
            output,
            load_profile(ROOT / "configs/extract-rules.toml"),
            corpus_ready=generated[1],
        )
    assert (output / "cases/dev-080/error.json").exists() and not (output / "READY.json").exists()


def test_semantic_result_can_be_saved_beside_external_review(generated, failed_run, tmp_path):
    run, sha, _, _ = failed_run
    audit = tmp_path / "audit"
    audit_queue(generated[0], run, audit, corpus_ready=generated[1], run_ready=sha)
    review = json.loads((audit / "review-template.json").read_text())
    review["reviewer"] = "software-control"
    path = tmp_path / "decision.json"
    path.write_bytes(encoded(review))
    result = record_semantic_review(
        audit, path, tmp_path / "semantic", audit_ready=digest((audit / "READY.json").read_bytes())
    )
    assert result["supported_rate"] is None and result["semantic_support"] == "not_assessed"
    assert result["approval_available"] is False and result["quality_gate"] == "not_assessed"


if __name__ == "__main__":
    raise SystemExit(main())
