"""Explicit development-only operator harness; never called by mapping or HTTP.

Extraction reads public source metadata only. Preparation reads independent development labels
in a separate invocation after predictions are saved. This is procedural, not OS isolation.
"""

import argparse
import hashlib
import json
import os
import signal
import stat
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any, Literal
from uuid import UUID, uuid4

from alembic import command
from alembic.config import Config
from pydantic import Field, TypeAdapter

from extraction_workbench.api import (
    FLAGS,
    ROOT,
    SavedEvaluationManifest,
    Workbench,
    fail,
    safe_error,
)
from extraction_workbench.artifacts import ArtifactStore
from extraction_workbench.audit_gate import (
    ACCEPTED_REVIEW_SHA256,
    AuditAuthorization,
    AuditGateError,
    audit_documents,
    audit_identity,
    load_audit,
    verify_audit,
    verify_saved_audit,
)
from extraction_workbench.config import ProcessingProfile, load_profile
from extraction_workbench.contracts import (
    MAX_DOCUMENT_ROWS,
    Attempt,
    NonemptyText,
    Sha256,
    StrictRecord,
    Usage,
)
from extraction_workbench.evaluation import (
    HEADER_ROLES,
    LABEL_VERSION,
    ROW_ROLES,
    SCORER_VERSION,
    ExpectedCase,
    SavedPrediction,
    ScoreDataset,
    ScoreDocument,
    ScoreField,
    ScoreRow,
)
from extraction_workbench.pipeline import AuditedRoutedPipeline
from extraction_workbench.pipeline import _manifest as pipeline_manifest
from extraction_workbench.storage import journal_engine

PROJECTION_VERSION = "extract-observable-projection-v1"
MAX_RECORD = 50_000_000
REFERENCE = ROOT / "data/manifests/extract-initial.json"


class BaselineError(ValueError):
    """Safe code only; no raw labels, source text or arbitrary exception messages."""


class SourceInput(StrictRecord):
    case_id: str = Field(pattern=r"^dev-[0-9]{3}$")
    path: NonemptyText
    sha256: Sha256
    byte_count: int = Field(ge=1, le=20_000_000)


class ObservableField(StrictRecord):
    status: Literal["extracted", "missing", "ambiguous", "unreadable"]
    value: NonemptyText | None
    raw_text: str | None
    evidence: tuple[dict[str, Any], ...]


class ObservableLabel(StrictRecord):
    schema_version: Literal["observable-labels-v1"]
    record_id: NonemptyText
    source_sha256: Sha256
    row_count: int = Field(ge=0, le=MAX_DOCUMENT_ROWS)
    fields: dict[str, ObservableField]


def encoded(value: Any) -> bytes:
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    ).encode()


def digest(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def plain(path: Path) -> Path:
    """Reject existing symlink components, including broken links, before resolution."""
    path = path.absolute()
    if ".." in path.parts or any(p.is_symlink() for p in (path, *path.parents)):
        raise BaselineError("unsafe_path")
    return path


def read_file(root: Path, name: str, maximum: int = MAX_RECORD) -> bytes:
    relative = Path(name)
    if relative.is_absolute() or not relative.parts or ".." in relative.parts:
        raise BaselineError("unsafe_path")
    path = plain(plain(root) / relative)
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(descriptor, "rb") as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            raise BaselineError("invalid_file")
        payload = stream.read(maximum + 1)
    if len(payload) > maximum:
        raise BaselineError("input_too_large")
    return payload


def checked_file(root: Path, name: str, sha256: str, maximum: int = MAX_RECORD) -> bytes:
    payload = read_file(root, name, maximum)
    if digest(payload) != sha256:
        raise BaselineError("hash_mismatch")
    return payload


def write_file(root: Path, name: str, payload: bytes, hashes: dict[str, str]) -> None:
    target = plain(root / name)
    target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with target.open("xb") as stream:
        stream.write(payload)
        stream.flush()
        os.fsync(stream.fileno())
    target.chmod(0o400)
    hashes[name] = digest(payload)


def finish(root: Path, receipt: dict[str, Any], hashes: dict[str, str]) -> dict[str, Any]:
    receipt = {**FLAGS, **receipt, "files": dict(hashes)}
    write_file(root, "READY.json", encoded(receipt), {})
    for path in (root, *sorted(p for p in root.rglob("*") if p.is_dir())):
        descriptor = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(descriptor)
        finally:
            os.close(descriptor)
    return receipt


def new_root(output: Path, inputs: tuple[Path, ...]) -> Path:
    output = plain(output)
    for source in inputs:
        source = plain(source)
        if output == source or source in output.parents or output in source.parents:
            raise BaselineError("overlapping_output")
    output.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    output.mkdir(mode=0o700)  # never adopt an existing or partial directory
    return output


def load_corpus(root: Path, reference: Path = REFERENCE) -> tuple[dict[str, Any], bytes]:
    payload = read_file(root, "manifest.json", 1_000_000)
    if read_file(root, "READY", 100) != (digest(payload) + "\n").encode():
        raise BaselineError("corpus_not_ready")
    manifest: dict[str, Any] = json.loads(payload)
    if manifest != json.loads(read_file(reference.parent, reference.name, 1_000_000)):
        raise BaselineError("reference_manifest_mismatch")
    if (
        manifest["schema_version"] != "extract-fixtures-v1"
        or manifest["label_version"] != LABEL_VERSION
        or len(manifest["records"]) != 12
        or len(manifest["smoke_record_ids"]) != 10
    ):
        raise BaselineError("invalid_initial_scope")
    sources = source_inputs(manifest)
    ids = {s.case_id for s in sources}
    if (
        len(ids) != 12
        or len({s.sha256 for s in sources}) != 12
        or len(set(manifest["smoke_record_ids"])) != 10
        or not set(manifest["smoke_record_ids"]) <= ids
        or any(r["split"] != "development" for r in manifest["records"])
        or any(
            r["source_format"] not in {"native_pdf", "raster_pdf", "png", "jpeg"}
            for r in manifest["records"]
        )
    ):
        raise BaselineError("invalid_initial_membership")
    return manifest, payload


def source_inputs(manifest: dict[str, Any]) -> tuple[SourceInput, ...]:
    return tuple(
        SourceInput(
            case_id=r["record_id"],
            path=r["source"]["path"],
            sha256=r["source"]["sha256"],
            byte_count=r["source"]["byte_count"],
        )
        for r in manifest["records"]
    )


def code_identity() -> str:
    """Bind a committed, clean implementation plus actual package bytes, not a supplied tag."""
    paths = (
        "src",
        "pyproject.toml",
        "uv.lock",
        "migrations",
        "alembic.ini",
        "data/manifests/extract-initial.json",
        "configs/extract-rules.toml",
    )
    commit = subprocess.check_output(
        ("git", "rev-parse", "HEAD"), cwd=ROOT, text=True, stderr=subprocess.DEVNULL
    ).strip()
    dirty = subprocess.run(
        ("git", "diff", "--quiet", "HEAD", "--", *paths), cwd=ROOT, check=False
    ).returncode
    untracked = subprocess.check_output(
        ("git", "ls-files", "--others", "--exclude-standard", "--", *paths), cwd=ROOT
    )
    if dirty or untracked:
        raise BaselineError("implementation_not_committed")
    code = hashlib.sha256()
    package = Path(__file__).resolve().parent
    for path in sorted(package.rglob("*.py")):
        code.update(str(path.relative_to(package)).encode() + b"\0" + path.read_bytes() + b"\0")
    return f"git:{commit};package:{code.hexdigest()}"


def extract(
    corpus: Path,
    output: Path,
    profile: ProcessingProfile,
    *,
    reference: Path = REFERENCE,
    cancelled: threading.Event | None = None,
    audit: AuditAuthorization | None = None,
) -> tuple[dict[str, Any], int]:
    """No label reads. IDs/metadata join outside extraction; only source bytes go to ingest."""
    documents: dict[str, bytes] = {}
    if audit is not None:
        try:
            verify_audit(audit, profile)
            documents = audit_documents(audit, profile)
        except AuditGateError as error:
            raise BaselineError(str(error)) from None
    if profile.mode != "rules":
        raise BaselineError("rules_profile_required")
    manifest, payload = load_corpus(corpus, reference)
    sources = source_inputs(manifest)
    # Verify every intended input before creating the dedicated runtime.
    for source in sources:
        data = checked_file(corpus, source.path, source.sha256, profile.limits.max_upload_bytes)
        if len(data) != source.byte_count:
            raise BaselineError("source_size_mismatch")
    faults = {}
    for fault in manifest["fault_payloads"]:
        data = checked_file(corpus, fault["path"], fault["sha256"])
        if len(data) != fault["byte_count"]:
            raise BaselineError("fault_size_mismatch")
        faults[fault["path"]] = data
    identity = code_identity()
    if audit is None:
        fallback_manifest = pipeline_manifest(profile, ROOT)
    else:
        fallback_manifest = pipeline_manifest(
            profile, ROOT, pipeline_version=AuditedRoutedPipeline.pipeline_version, audit=audit
        )
    inputs = (corpus,) if audit is None else (corpus, Path(audit.collection), Path(audit.review))
    output = new_root(output, inputs)
    hashes: dict[str, str] = {}
    batch_id = str(uuid4())
    write_file(
        output, "source-inputs.json", encoded([s.model_dump(mode="json") for s in sources]), hashes
    )
    write_file(output, "configuration.json", encoded(profile.model_dump(mode="json")), hashes)
    write_file(output, "versions.json", fallback_manifest.model_dump_json().encode(), hashes)
    write_file(output, "public-manifest.json", payload, hashes)
    if audit is not None:
        write_file(output, "audit-authorization.json", audit.model_dump_json().encode(), hashes)
        for name, data in documents.items():
            write_file(output, name, data, hashes)
    for name, data in faults.items():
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
    predictions: list[SavedPrediction] = []
    outcomes: list[dict[str, Any]] = []
    cancelled = cancelled if cancelled is not None else threading.Event()
    exit_code = 0
    with Workbench(output / "journal.sqlite", output / "artifacts", (profile,)) as service:
        if audit is not None:
            service.pipeline = AuditedRoutedPipeline(service.journal, service.files, audit=audit)
        for source in sources:
            if cancelled.is_set():
                outcomes.append({"case_id": source.case_id, "state": "not_executed"})
                exit_code = 130
                continue
            origin = time.monotonic()
            document_id = None
            attempt_id = None
            prefix = f"cases/{source.case_id}"
            try:
                data = checked_file(
                    corpus, source.path, source.sha256, profile.limits.max_upload_bytes
                )
                ingestion = service.ingest((data,), Path(source.path).name)
                document_id = ingestion.document.document_id
                write_file(
                    output, prefix + "/ingestion.json", ingestion.model_dump_json().encode(), hashes
                )

                def started(attempt: Attempt, case_prefix: str = prefix) -> None:
                    nonlocal attempt_id
                    attempt_id = attempt.attempt_id
                    write_file(
                        output,
                        case_prefix + "/started.json",
                        attempt.model_dump_json().encode(),
                        hashes,
                    )

                result = service.process(
                    document_id, profile, on_started=started, cancelled=cancelled
                )
                attempt = result.attempt
                if attempt.state == "created" or attempt.state == "running":
                    raise BaselineError("nonterminal_pipeline_result")
                if attempt.version_manifest != fallback_manifest:
                    raise BaselineError("pipeline_identity_changed")
                snapshot = service.inspect_attempt(attempt.attempt_id)
                if service.journal.get_attempt(attempt.attempt_id) != attempt or (
                    snapshot["candidate"]
                    != (result.candidate.model_dump(mode="json") if result.candidate else None)
                ):
                    raise BaselineError("persisted_result_mismatch")
                for key in snapshot["artifact_ids"]:
                    record = service.journal.artifact_for_attempt(attempt.attempt_id, UUID(key))
                    if record is None:
                        raise BaselineError("missing_attempt_artifact")
                    service.files.read_bytes(
                        record.artifact_id,
                        lookup=service.journal.get_artifact,
                        max_bytes=record.byte_count,
                    )
                write_file(
                    output, prefix + "/pipeline.json", result.model_dump_json().encode(), hashes
                )
                write_file(output, prefix + "/inspection.json", encoded(snapshot), hashes)
                prediction = SavedPrediction(
                    case_id=source.case_id,
                    source_sha256=source.sha256,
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
                if attempt.state != "succeeded":
                    exit_code = max(exit_code, 1)
                outcomes.append(
                    {
                        "case_id": source.case_id,
                        "state": attempt.state,
                        "document_id": str(document_id),
                        "attempt_id": str(attempt.attempt_id),
                        "error_code": attempt.reason.code if attempt.reason else None,
                    }
                )
            except Exception as error:
                safe = (
                    fail(str(error), stage="baseline")
                    if isinstance(error, BaselineError)
                    else safe_error(error)
                )
                attempt_id = attempt_id or safe.failure.attempt_id
                # An exception after attempt creation can have an unknown publication outcome.
                # Keep its journal/started receipt, but never invent a terminal prediction.
                if attempt_id is None:
                    predictions.append(
                        SavedPrediction(
                            case_id=source.case_id,
                            source_sha256=source.sha256,
                            configuration_sha256=profile.configuration_sha256,
                            code_identity=identity,
                            mode="rules",
                            execution_kind="real_adapter",
                            document_id=safe.failure.document_id or document_id,
                            attempt_id=None,
                            state="failed",
                            candidate=None,
                            error=safe.failure,
                            duration=time.monotonic() - origin,
                            usage=Usage(input_tokens=None, output_tokens=None),
                            trace_artifact_ids=(),
                            version_manifest=fallback_manifest,
                        )
                    )
                write_file(
                    output, prefix + "/error.json", safe.failure.model_dump_json().encode(), hashes
                )
                outcomes.append(
                    {
                        "case_id": source.case_id,
                        "state": "execution_error",
                        "document_id": str(document_id) if document_id else None,
                        "attempt_id": str(attempt_id) if attempt_id else None,
                        "error_code": safe.failure.code,
                    }
                )
                exit_code = max(exit_code, 1)
    if cancelled.is_set():
        exit_code = 130
    write_file(
        output,
        "predictions.json",
        encoded([p.model_dump(mode="json") for p in predictions]),
        hashes,
    )
    write_file(output, "outcomes.json", encoded(outcomes), hashes)
    receipt = finish(
        output,
        {
            "version": "extract-native-batch-v1"
            if audit is None
            else "extract-audited-rules-batch-v1",
            "batch_id": batch_id,
            "public_manifest_sha256": digest(payload),
            "code_identity": identity,
            "configuration_sha256": profile.configuration_sha256,
            "intended_case_count": len(sources),
            "smoke_case_count": 10,
            "prediction_count": len(predictions),
            "execution_complete": len(predictions) == len(sources) and not cancelled.is_set(),
            "unpredicted_case_ids": [
                s.case_id for s in sources if s.case_id not in {p.case_id for p in predictions}
            ],
            "extraction_exit_code": exit_code,
            "quality_gate": "not_assessed",
            "faults": "retained_inert_payloads; no model-response stage in rules mapping",
            "resources": {"peak_memory": None},
            "scorer_version": SCORER_VERSION,
            "scorer_sha256": digest((Path(__file__).parent / "evaluation.py").read_bytes()),
            **(
                {}
                if audit is None
                else {
                    "audit_authorization_sha256": audit.authorization_sha256,
                    "audit_collection_sha256": audit.collection_sha256,
                    "audit_review_sha256": audit.review_sha256,
                    "pipeline_id": fallback_manifest.pipeline_id,
                }
            ),
        },
        hashes,
    )
    return receipt, exit_code


def project_label(payload: bytes, record_id: str, source_sha256: str) -> ScoreDocument:
    label = ObservableLabel.model_validate_json(payload)
    if (label.record_id, label.source_sha256) != (record_id, source_sha256):
        raise BaselineError("label_identity_mismatch")
    roles = set(HEADER_ROLES) | {
        f"line_items.{index}.{role}" for index in range(label.row_count) for role in ROW_ROLES
    }
    if set(label.fields) != roles:
        raise BaselineError("label_field_membership")
    projected = {}
    for role, field in label.fields.items():
        # Preserve the generator's observable statuses and values; no normalizer is called.
        if (
            (field.status == "extracted" and (not field.raw_text or not field.evidence))
            or (field.status == "missing" and (field.raw_text is not None or field.evidence))
            or (field.status == "ambiguous" and not field.raw_text)
        ):
            raise BaselineError("invalid_observable_field")
        projected[role] = ScoreField(value=field.value, status=field.status)
    kind = projected["document_type"]
    if kind.status != "extracted" or kind.value not in {"invoice", "quotation"}:
        raise BaselineError("invalid_document_type_label")
    return ScoreDocument.model_validate(
        {
            "document_type": kind.value,
            **{role: projected[role] for role in HEADER_ROLES[1:]},
            "line_items": tuple(
                ScoreRow(
                    source_order=index,
                    **{role: projected[f"line_items.{index}.{role}"] for role in ROW_ROLES},
                )
                for index in range(label.row_count)
            ),
        }
    )


def prepare(
    corpus: Path,
    run: Path,
    output: Path,
    profile: ProcessingProfile,
    *,
    reference: Path = REFERENCE,
) -> dict[str, Any]:
    """Explicit label-reading operator phase. Never invoked from extract/process/HTTP."""
    manifest, payload = load_corpus(corpus, reference)
    ready = json.loads(read_file(run, "READY.json"))
    if ready["version"] not in {"extract-native-batch-v1", "extract-audited-rules-batch-v1"} or (
        ready["public_manifest_sha256"] != digest(payload)
        or ready["configuration_sha256"] != profile.configuration_sha256
        or ready["intended_case_count"] != 12
        or ready["smoke_case_count"] != 10
    ):
        raise BaselineError("run_identity_mismatch")
    for name, sha256 in ready["files"].items():
        checked_file(run, name, sha256)
    for name in ("predictions.json", "source-inputs.json", "configuration.json", "outcomes.json"):
        if name not in ready["files"]:
            raise BaselineError("missing_run_record")
    audit = None
    if ready["version"] == "extract-audited-rules-batch-v1":
        names = (
            "audit-authorization.json",
            "audit-review.json",
            "audit-manifest.json",
            "audit-collection-ready.json",
        )
        if any(name not in ready["files"] for name in names):
            raise BaselineError("missing_audit_record")
        try:
            audit = AuditAuthorization.model_validate_json(
                read_file(run, "audit-authorization.json")
            )
            verify_saved_audit(audit, {name: read_file(run, name) for name in names[1:]}, profile)
        except (AuditGateError, ValueError):
            raise BaselineError("audit_snapshot_mismatch") from None
        if (
            ready["audit_authorization_sha256"],
            ready["audit_collection_sha256"],
            ready["audit_review_sha256"],
        ) != (audit.authorization_sha256, audit.collection_sha256, audit.review_sha256):
            raise BaselineError("audit_snapshot_mismatch")
        if ready["scorer_version"] != SCORER_VERSION or ready["scorer_sha256"] != digest(
            (Path(__file__).parent / "evaluation.py").read_bytes()
        ):
            raise BaselineError("scorer_identity_mismatch")
    sources = source_inputs(manifest)
    if json.loads(read_file(run, "source-inputs.json")) != [
        s.model_dump(mode="json") for s in sources
    ]:
        raise BaselineError("source_join_mismatch")
    saved_profile = ProcessingProfile.model_validate_json(read_file(run, "configuration.json"))
    if saved_profile != profile or profile.mode != "rules":
        raise BaselineError("run_profile_mismatch")
    predictions_payload = read_file(run, "predictions.json")
    predictions = TypeAdapter(tuple[SavedPrediction, ...]).validate_json(predictions_payload)
    expected_sources = {s.case_id: s.sha256 for s in sources}
    seen = set()
    for prediction in predictions:
        if audit is not None and (
            prediction.version_manifest is None
            or prediction.version_manifest.pipeline_id != ready["pipeline_id"]
            or audit_identity(audit) not in prediction.version_manifest.identities
        ):
            raise BaselineError("audit_prediction_mismatch")
        if prediction.case_id in seen or (
            expected_sources.get(prediction.case_id) != prediction.source_sha256
            or prediction.configuration_sha256 != profile.configuration_sha256
            or prediction.code_identity != ready["code_identity"]
            or prediction.mode != "rules"
            or prediction.execution_kind != "real_adapter"
        ):
            raise BaselineError("prediction_join_mismatch")
        seen.add(prediction.case_id)
    if ready["prediction_count"] != len(predictions) or (
        set(ready["unpredicted_case_ids"]) != set(expected_sources) - seen
    ):
        raise BaselineError("prediction_accounting_mismatch")
    cases = []
    labels: dict[str, bytes] = {}
    provenance = []
    for record in manifest["records"]:
        identity = record["record_id"]
        original = checked_file(
            corpus, f"private-labels/{identity}.json", record["observable_labels_sha256"]
        )
        label = project_label(original, identity, record["source"]["sha256"])
        if label.document_type != record["document_type"]:
            raise BaselineError("label_type_mismatch")
        projected = encoded(label.model_dump(mode="json"))
        projected_hash = digest(projected)
        labels[projected_hash] = projected
        provenance.append(
            {
                "case_id": identity,
                "original_label_sha256": digest(original),
                "projected_label_sha256": projected_hash,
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
                label_sha256=projected_hash,
                expected=label,
            )
        )
    dataset = ScoreDataset(
        dataset_sha256=digest(encoded([c.model_dump(mode="json") for c in cases])),
        cases=tuple(cases),
    )
    dataset_payload = encoded(dataset.model_dump(mode="json"))
    saved_manifest = SavedEvaluationManifest(
        version="extract-saved-eval-v1",
        dataset_file_sha256=digest(dataset_payload),
        predictions_file_sha256=digest(predictions_payload),
        configuration_sha256=profile.configuration_sha256,
        code_identity=ready["code_identity"],
        mode="rules",
        expected_errors={},
    )
    output = new_root(output, (corpus, run))
    hashes: dict[str, str] = {}
    write_file(output, "dataset.json", dataset_payload, hashes)
    write_file(output, "predictions.json", predictions_payload, hashes)
    write_file(output, "manifest.json", saved_manifest.model_dump_json().encode(), hashes)
    for sha256, data in labels.items():
        write_file(output, f"labels/{sha256}.json", data, hashes)
    write_file(
        output,
        "projection.json",
        encoded(
            {
                "projection_version": PROJECTION_VERSION,
                "projection_code_sha256": digest(Path(__file__).read_bytes()),
                "public_manifest_sha256": digest(payload),
                "labels": provenance,
                "source_run_ready_sha256": digest(read_file(run, "READY.json")),
                "scorer_version_at_extraction": ready["scorer_version"],
                "scorer_sha256_at_extraction": ready["scorer_sha256"],
                "scorer_sha256_at_preparation": digest(
                    (Path(__file__).parent / "evaluation.py").read_bytes()
                ),
                "source_kind_counts": {
                    kind: sum(c.source_kind == kind for c in cases)
                    for kind in ("native", "scanned", "mixed")
                },
                "access_limit": "procedural development-only; not OS isolation",
                **(
                    {}
                    if audit is None
                    else {
                        "audit_authorization_sha256": audit.authorization_sha256,
                        "audit_review_sha256": audit.review_sha256,
                        "audit_collection_sha256": audit.collection_sha256,
                    }
                ),
            }
        ),
        hashes,
    )
    return finish(
        output,
        {
            "version": "extract-native-prepared-v1"
            if audit is None
            else "extract-audited-prepared-v1",
            "batch_id": ready["batch_id"],
            "case_count": len(cases),
            "smoke_case_count": 10,
            "dataset_sha256": dataset.dataset_sha256,
            "quality_gate": "not_assessed",
            **({} if audit is None else {"audit_authorization_sha256": audit.authorization_sha256}),
        },
        hashes,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("extract", "extract-audited", "prepare"):
        selected = sub.add_parser(name)
        selected.add_argument("--corpus", type=Path, required=True)
        selected.add_argument("--output", type=Path, required=True)
        selected.add_argument("--config", type=Path, required=True)
        if name == "prepare":
            selected.add_argument("--run", type=Path, required=True)
        if name == "extract-audited":
            selected.add_argument("--audit-collection", type=Path, required=True)
            selected.add_argument("--audit-review", type=Path, required=True)
            selected.add_argument("--review-sha256", default=ACCEPTED_REVIEW_SHA256)
    args = parser.parse_args(argv)
    try:
        output = plain(args.output)
        if ROOT / "var" not in output.parents:
            raise BaselineError("output_must_be_under_project_var")
        profile = load_profile(args.config)
        if args.command == "prepare":
            receipt = prepare(args.corpus, args.run, output, profile)
            exit_code = 0
        else:
            audit = None
            if args.command == "extract-audited":
                audit = load_audit(
                    args.audit_collection,
                    args.audit_review,
                    profile,
                    expected_review_sha256=args.review_sha256,
                )
            cancelled = threading.Event()
            previous = signal.signal(signal.SIGINT, lambda *_: cancelled.set())
            try:
                if audit is None:
                    receipt, exit_code = extract(args.corpus, output, profile, cancelled=cancelled)
                else:
                    receipt, exit_code = extract(
                        args.corpus, output, profile, cancelled=cancelled, audit=audit
                    )
            finally:
                signal.signal(signal.SIGINT, previous)
        print(json.dumps(receipt, sort_keys=True))
        return exit_code
    except KeyboardInterrupt:
        return 130
    except Exception as error:
        code = (
            str(error)
            if isinstance(error, (BaselineError, AuditGateError))
            else "baseline_operation_failed"
        )
        print(json.dumps({"error": code, "quality_gate": "not_assessed"}), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
