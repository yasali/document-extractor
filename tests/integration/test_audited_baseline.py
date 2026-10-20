"""Audited path faults on owned synthetic data and fixed workers; no actual OCR/corpus."""

import io
import json
import runpy
import threading
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from reportlab.pdfgen.canvas import Canvas
from sqlalchemy import text

from extraction_workbench import baseline
from extraction_workbench.artifacts import ArtifactStore
from extraction_workbench.audit_gate import AuditGateError, audit_identity, load_audit
from extraction_workbench.ingestion import Ingester
from extraction_workbench.pipeline import AuditedRoutedPipeline, PipelineError, _manifest
from extraction_workbench.storage import Journal, journal_engine
from extraction_workbench.worker import AuditedRulesRequest, RulesReply

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = runpy.run_path(str(ROOT / "tests/unit/test_audit_gate.py"))


@pytest.fixture
def context(tmp_path):
    p, collection, review, expected = FIXTURES["make_gate"](tmp_path)
    auth = load_audit(collection, review, p, expected_review_sha256=expected)
    database = tmp_path / "journal.sqlite"
    engine = journal_engine(database)
    config = Config(str(ROOT / "alembic.ini"))
    with engine.begin() as connection:
        config.attributes["connection"] = connection
        command.upgrade(config, "head")
    journal = Journal(engine)
    with ArtifactStore(tmp_path / "files", create=True) as files:
        stream = io.BytesIO()
        doc = Canvas(stream, pagesize=(600, 800), invariant=1)
        for y, text in [(720, "Invoice INV-100"), (680, "Currency: USD"), (640, "Total: 246.80")]:
            doc.drawString(40, y, text)
        doc.showPage()
        doc.save()
        accepted = Ingester(files, journal, p.limits).ingest(
            (stream.getvalue(),), original_filename="independent.pdf"
        )
        yield p, auth, journal, files, accepted
    engine.dispose()


def test_audited_native_run_publishes_gate_bound_candidate(context):
    p, auth, journal, files, accepted = context
    result = AuditedRoutedPipeline(journal, files, audit=auth).process(
        accepted.document.document_id, p
    )
    assert result.attempt.state == "succeeded"
    assert result.candidate.printed_total.value == "246.80"
    assert audit_identity(auth) in result.attempt.version_manifest.identities
    assert result.attempt.version_manifest == _manifest(
        p, ROOT, pipeline_version=AuditedRoutedPipeline.pipeline_version, audit=auth
    )
    assert journal.get_attempt(result.attempt.attempt_id) == result.attempt


def test_missing_gate_fails_before_attempt_or_worker(context):
    p, auth, journal, files, accepted = context
    pipeline = AuditedRoutedPipeline(journal, files, audit=auth)
    Path(auth.review).unlink()
    with pytest.raises((AuditGateError, PipelineError)):
        pipeline.process(accepted.document.document_id, p)
    with journal.engine.connect() as connection:
        assert connection.scalar(text("SELECT count(*) FROM attempts")) == 0


def test_audited_worker_protocol_roundtrip_and_stale_proof_rejection(tmp_path):
    p, c, r, sha = FIXTURES["make_gate"](tmp_path)
    auth = load_audit(c, r, p, expected_review_sha256=sha)
    helpers = runpy.run_path(str(ROOT / "tests/unit/test_rules_mapping.py"))
    source, document, attempt, pages = helpers["snapshot"](
        [
            ("Invoice INV-100", 40.0, 30.0),
            ("Currency: USD", 40.0, 60.0),
            ("Total: 246.80", 40.0, 90.0),
        ],
        selected_profile=p,
        whole_regions=True,
    )
    attempt = attempt.model_copy(
        update={
            "version_manifest": _manifest(
                p, ROOT, pipeline_version=AuditedRoutedPipeline.pipeline_version, audit=auth
            )
        }
    )
    pages = tuple(page.model_copy(update={"method": "paddleocr"}) for page in pages)
    request = AuditedRulesRequest(
        operation="audited_rules",
        source=source,
        document=document,
        attempt=attempt,
        profile=p,
        observations=pages,
        audit=auth,
    )
    from extraction_workbench import worker

    restored = worker._REQUEST.validate_json(request.model_dump_json())
    result = worker._execute(restored)
    assert isinstance(result, RulesReply) and result.result.proposal.printed_total.value == "246.80"
    r.write_text("{}")
    with pytest.raises(worker.WorkerError, match="invalid_worker_request"):
        worker._execute(restored)


def test_invalid_gate_precedes_batch_runtime_or_corpus_access(tmp_path, monkeypatch):
    p, c, r, expected = FIXTURES["make_gate"](tmp_path)
    auth = load_audit(c, r, p, expected_review_sha256=expected)
    r.unlink()
    monkeypatch.setattr(
        baseline, "load_corpus", lambda *a, **k: pytest.fail("corpus read before gate")
    )
    with pytest.raises(baseline.BaselineError):
        baseline.extract(tmp_path / "absent-corpus", tmp_path / "run", p, audit=auth)
    assert not (tmp_path / "run").exists()


def simulated_batch(tmp_path, monkeypatch, *, cancel_after=None, unknown_case=None):
    """Independent 12-source/label scaffolding; all service outcomes below are simulated."""
    from datetime import UTC, datetime
    from types import SimpleNamespace
    from uuid import uuid4

    from extraction_workbench.contracts import Attempt, Failure
    from extraction_workbench.pipeline import PipelineRun

    helpers = runpy.run_path(str(ROOT / "tests/unit/test_baseline.py"))
    corpus, reference, manifest = helpers["corpus"](tmp_path)
    labels = corpus / "private-labels"
    labels.mkdir()
    for row in manifest["records"]:
        label = helpers["label"]()
        label.update(record_id=row["record_id"], source_sha256=row["source"]["sha256"])
        data = baseline.encoded(label)
        (labels / (row["record_id"] + ".json")).write_bytes(data)
        row["observable_labels_sha256"] = baseline.digest(data)
    helpers["publish"](corpus, reference, manifest)
    p, c, r, expected = FIXTURES["make_gate"](tmp_path)
    auth = load_audit(c, r, p, expected_review_sha256=expected)
    fallback = _manifest(
        p, ROOT, pipeline_version=AuditedRoutedPipeline.pipeline_version, audit=auth
    )
    cancelled = threading.Event()
    stored = {}
    calls = []

    class FixedPipeline:
        pipeline_version = AuditedRoutedPipeline.pipeline_version

        def __init__(self, journal, files, *, audit):
            assert audit == auth

        def process(self, document_id, profile, *, on_started, cancelled):
            calls.append(document_id)
            aid = uuid4()
            now = datetime.now(UTC)
            attempt = Attempt(
                attempt_id=aid,
                document_id=document_id,
                retry_of_attempt_id=None,
                profile_id=p.profile_id,
                configuration_sha256=p.configuration_sha256,
                version_manifest=fallback,
                state="running",
                started_at=now,
                finished_at=None,
                reason=None,
            )
            on_started(attempt)
            if len(calls) == unknown_case:
                raise RuntimeError("simulated unknown publication outcome")
            failure = Failure(
                code="unclassifiable_document",
                message="Simulated only.",
                stage="rules_mapping",
                document_id=document_id,
                attempt_id=aid,
                page_number=None,
                unit_id=None,
                limit_name=None,
                configured_limit=None,
                observed_value=None,
                retryable=False,
            )
            terminal = attempt.model_copy(
                update={"state": "failed", "finished_at": now, "reason": failure}
            )
            stored[aid] = terminal
            if len(calls) == cancel_after:
                cancelled.set()
            return PipelineRun(
                attempt=terminal, candidate=None, observations=(), workers=(), artifacts=()
            )

    class FixedWorkbench:
        def __init__(self, *a):
            self.journal = SimpleNamespace(get_attempt=stored.get)
            self.files = SimpleNamespace()

        def __enter__(self):
            return self

        def __exit__(self, *a):
            pass

        def ingest(self, data, name):
            identity = uuid4()
            return SimpleNamespace(
                document=SimpleNamespace(document_id=identity),
                model_dump_json=lambda: json.dumps(
                    {"document_id": str(identity), "simulation": True}
                ),
            )

        def process(self, *a, **k):
            return self.pipeline.process(*a, **k)

        def inspect_attempt(self, identity):
            return {"candidate": None, "artifact_ids": []}

    monkeypatch.setattr(baseline, "code_identity", lambda: "simulated-independent-batch-not-real")
    monkeypatch.setattr(baseline, "Workbench", FixedWorkbench)
    monkeypatch.setattr(baseline, "AuditedRoutedPipeline", FixedPipeline)
    root = tmp_path / "batch"
    receipt, status = baseline.extract(
        corpus, root, p, reference=reference, cancelled=cancelled, audit=auth
    )
    return p, auth, corpus, reference, root, receipt, status


@pytest.mark.parametrize("mode", ["complete", "cancel", "unknown"])
def test_audited_batch_keeps_twelve_cases_and_frozen_ten_case_smoke(tmp_path, monkeypatch, mode):
    p, auth, corpus, reference, root, receipt, status = simulated_batch(
        tmp_path,
        monkeypatch,
        cancel_after=2 if mode == "cancel" else None,
        unknown_case=5 if mode == "unknown" else None,
    )
    assert receipt["version"] == "extract-audited-rules-batch-v1"
    assert receipt["intended_case_count"] == 12 and receipt["smoke_case_count"] == 10
    assert receipt["prediction_count"] == {"complete": 12, "cancel": 2, "unknown": 11}[mode]
    assert status == (130 if mode == "cancel" else 1)
    assert receipt["audit_authorization_sha256"] == auth.authorization_sha256
    assert len(json.loads((root / "outcomes.json").read_bytes())) == 12
    assert (root / "audit-review.json").read_bytes() == Path(auth.review).read_bytes()
    assert receipt["execution_complete"] is (mode == "complete")
    assert len(receipt["unpredicted_case_ids"]) == {"complete": 0, "cancel": 10, "unknown": 1}[mode]
    # Preparation consumes the frozen review snapshot, not a new provider/geometry claim.
    Path(auth.review).unlink()
    output = tmp_path / "prepared"
    prepared = baseline.prepare(corpus, root, output, p, reference=reference)
    assert prepared["case_count"] == 12 and prepared["smoke_case_count"] == 10
    assert prepared["version"] == "extract-audited-prepared-v1"
    assert (root / "predictions.json").read_bytes() == (output / "predictions.json").read_bytes()
    from extraction_workbench.api import evaluate_saved

    for split, count in [("dev", 12), ("smoke", 10)]:
        report, exit_code = evaluate_saved(output, tmp_path / ("report-" + split), split, p)
        assert report["case_count"] == count and exit_code == 1


def test_snapshot_hash_mismatch_precedes_label_projection(tmp_path, monkeypatch):
    p, auth, corpus, reference, root, receipt, status = simulated_batch(tmp_path, monkeypatch)
    (root / "audit-review.json").chmod(0o600)
    (root / "audit-review.json").write_text("{}")
    monkeypatch.setattr(
        baseline, "project_label", lambda *a: pytest.fail("projected labels before checking hashes")
    )
    with pytest.raises(baseline.BaselineError):
        baseline.prepare(corpus, root, tmp_path / "prep", p, reference=reference)
    assert not (tmp_path / "prep").exists()


class FixedLineProbe:
    """Simulated OCR lines; no SDK call. Positions exercise source geometry contracts only."""

    def __init__(self, fail=False):
        self.fail = fail

    def run(self, bitmap, profile, **kwargs):
        from uuid import uuid4

        from extraction_workbench.adapters import ocr
        from extraction_workbench.contracts import Point

        if self.fail:
            raise ocr.OCRError("ocr_provider_failed")
        assert kwargs["lock_fd"] is not None
        width, height = ocr.bitmap_info(bitmap, profile)
        polygons = tuple(
            tuple(
                Point(x=x * width, y=y * height)
                for x, y in ((0.1, y), (0.8, y), (0.8, y + 0.05), (0.1, y + 0.05))
            )
            for y in (0.1, 0.3, 0.5)
        )
        raw = ocr.OCRCapture(
            capture_id=uuid4(),
            adapter_version=ocr.ADAPTER_VERSION,
            bitmap_sha256=ocr.sha256(bitmap),
            width=width,
            height=height,
            coordinate_frame="input-bitmap-pixels",
            detector_polygons=polygons,
            regions=tuple(
                ocr.OCRRegion(
                    detector_index=i, polygon=polygon, text=value, score=0.5, recognition_order=i
                )
                for i, (polygon, value) in enumerate(
                    zip(
                        polygons, ("Invoice INV-100", "Currency: USD", "Total: 246.80"), strict=True
                    )
                )
            ),
            identities={"fixture": "simulated-not-real"},
            canonical_alignment_verified=False,
            proposal_only=True,
        )
        return raw, ocr.ProbeReceipt(
            pid=123,
            returncode=0,
            elapsed_seconds=0.01,
            output_bytes=1000,
            terminated=False,
            reaped=True,
        )


@pytest.mark.parametrize("fail", [False, True])
def test_saved_line_ocr_candidate_or_failed_page_without_publication(context, fail):
    from PIL import Image

    p, auth, journal, files, accepted = context
    image = io.BytesIO()
    Image.new("RGB", (600, 800), "white").save(image, format="PNG")
    accepted = Ingester(files, journal, p.limits).ingest(
        (image.getvalue(),), original_filename="fixed-ocr-input.png"
    )
    result = AuditedRoutedPipeline(
        journal, files, audit=auth, ocr_probe=FixedLineProbe(fail)
    ).process(accepted.document.document_id, p)
    assert audit_identity(auth) in result.attempt.version_manifest.identities
    if fail:
        assert result.attempt.state == "failed" and result.candidate is None
        assert result.observations[0].state == "failed"
        assert journal.get_candidate(result.attempt.attempt_id) is None
    else:
        assert (
            result.attempt.state == "succeeded" and result.candidate.printed_total.value == "246.80"
        )
        assert result.observations[0].method == "paddleocr"
        (reference,) = result.candidate.printed_total.evidence
        region = next(
            r for r in result.observations[0].regions if r.region_id == reference.region_id
        )
        assert region.text == "Total: 246.80" and (
            reference.raw_span.start,
            reference.raw_span.end,
        ) == (7, 13)
        assert journal.get_candidate(result.attempt.attempt_id) is not None


def test_audited_publication_error_cannot_leave_success(context, monkeypatch):
    from extraction_workbench.storage import JournalError

    p, auth, journal, files, accepted = context

    def fail(*a, **k):
        raise JournalError("simulated_publication_failure")

    monkeypatch.setattr(journal, "publish", fail)
    result = AuditedRoutedPipeline(journal, files, audit=auth).process(
        accepted.document.document_id, p
    )
    assert result.attempt.state == "failed" and result.candidate is None
    assert journal.get_candidate(result.attempt.attempt_id) is None


@pytest.mark.parametrize("failure", ["worker_failed", "response_limit_exceeded", "stage_timeout"])
def test_audited_mapping_worker_failures_preserve_observations(context, failure):
    from extraction_workbench.worker import OwnedWorker, WorkerError

    class FailingWorker(OwnedWorker):
        def run(self, request, **kwargs):
            if isinstance(request, AuditedRulesRequest):
                raise WorkerError(failure)
            return super().run(request, **kwargs)

    p, auth, journal, files, accepted = context
    result = AuditedRoutedPipeline(journal, files, audit=auth, worker=FailingWorker()).process(
        accepted.document.document_id, p
    )
    assert result.attempt.state == "failed" and result.candidate is None
    assert result.attempt.reason.code == failure
    assert len(result.observations) == 1 and result.observations[0].state == "observed"


def test_audited_cancellation_is_terminal_and_unpublished(context):
    p, auth, journal, files, accepted = context
    stop = threading.Event()
    stop.set()
    result = AuditedRoutedPipeline(journal, files, audit=auth).process(
        accepted.document.document_id, p, cancelled=stop
    )
    assert result.attempt.state == "interrupted" and result.candidate is None
    assert journal.get_candidate(result.attempt.attempt_id) is None


@pytest.mark.parametrize(
    "fault", ["missing_record", "receipt_digest", "prediction_manifest", "scorer"]
)
def test_incompatible_audited_run_is_rejected_before_labels(tmp_path, monkeypatch, fault):
    p, auth, corpus, reference, root, receipt, status = simulated_batch(tmp_path, monkeypatch)
    ready = json.loads((root / "READY.json").read_bytes())
    if fault == "missing_record":
        ready["files"].pop("audit-review.json")
    elif fault == "receipt_digest":
        ready["audit_review_sha256"] = "f" * 64
    elif fault == "scorer":
        ready["scorer_sha256"] = "f" * 64
    else:
        predictions = json.loads((root / "predictions.json").read_bytes())
        vm = predictions[0]["version_manifest"]
        vm["identities"] = [
            identity for identity in vm["identities"] if identity["component"] != "ocr"
        ]
        data = baseline.encoded(predictions)
        (root / "predictions.json").chmod(0o600)
        (root / "predictions.json").write_bytes(data)
        ready["files"]["predictions.json"] = baseline.digest(data)
    (root / "READY.json").chmod(0o600)
    (root / "READY.json").write_bytes(baseline.encoded(ready))
    monkeypatch.setattr(
        baseline, "project_label", lambda *a: pytest.fail("labels before audit validation")
    )
    with pytest.raises(baseline.BaselineError):
        baseline.prepare(corpus, root, tmp_path / "prep", p, reference=reference)
    assert not (tmp_path / "prep").exists()


def test_standalone_cli_selects_only_explicit_audited_path(tmp_path, monkeypatch, capsys):
    from extraction_workbench.adapters.ocr import profile_bytes

    p, collection, review, expected = FIXTURES["make_gate"](tmp_path)
    config = tmp_path / "profile.toml"
    config.write_bytes(profile_bytes(p))
    monkeypatch.setattr(baseline, "ROOT", tmp_path)
    seen = []

    def extract(corpus, output, profile, **kwargs):
        seen.append(kwargs.get("audit"))
        assert profile == p
        return {"simulated": True, "audit": kwargs["audit"].authorization_sha256}, 1

    monkeypatch.setattr(baseline, "extract", extract)
    args = [
        "extract-audited",
        "--corpus",
        str(tmp_path / "unread-corpus"),
        "--output",
        str(tmp_path / "var/run"),
        "--config",
        str(config),
        "--audit-collection",
        str(collection),
        "--audit-review",
        str(review),
        "--review-sha256",
        expected,
    ]
    assert baseline.main(args) == 1
    assert len(seen) == 1 and seen[0] is not None
    assert json.loads(capsys.readouterr().out)["simulated"] is True
    args[-1] = "f" * 64
    assert baseline.main(args) == 2 and len(seen) == 1
    assert json.loads(capsys.readouterr().err)["error"] == "audit_review_hash_mismatch"
    assert not (tmp_path / "var").exists()


def test_audited_manifest_cannot_substitute_another_dependency_lock(tmp_path):
    p, c, r, expected = FIXTURES["make_gate"](tmp_path)
    auth = load_audit(c, r, p, expected_review_sha256=expected)
    other = tmp_path / "other-project"
    other.mkdir()
    (other / "uv.lock").write_text("different lock")
    with pytest.raises(AuditGateError, match="audit_lock_mismatch"):
        _manifest(p, other, pipeline_version=AuditedRoutedPipeline.pipeline_version, audit=auth)
