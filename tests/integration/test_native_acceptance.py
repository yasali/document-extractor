"""Native MVP and synthetic twelve-case harness acceptance; not the real corpus baseline."""

import io
import json
import threading
from pathlib import Path
from uuid import UUID

import pytest
from PIL import Image
from test_native_pipeline import pdf

from extraction_workbench import baseline as b
from extraction_workbench.api import Workbench, evaluate_saved
from extraction_workbench.config import load_profile
from extraction_workbench.contracts import CandidateExtraction
from extraction_workbench.evaluation import HEADER_ROLES, ROW_ROLES, ScoreDataset

ROOT = Path(__file__).resolve().parents[2]


def synthetic_label(identity, sha):
    values = dict(
        zip(
            HEADER_ROLES,
            ("invoice", "ACME Tools", "INV-100", "2026-10-19", "USD", "40.00", "0.00", "999.00"),
            strict=True,
        )
    )
    for i in range(2):
        values.update(
            {
                f"line_items.{i}.{role}": value
                for role, value in zip(
                    ROW_ROLES, ("Steel bolt", "2", "10.00", "20.00"), strict=True
                )
            }
        )
    return b.encoded(
        {
            "schema_version": "observable-labels-v1",
            "record_id": identity,
            "source_sha256": sha,
            "row_count": 2,
            "fields": {
                key: {
                    "value": value,
                    "status": "extracted",
                    "raw_text": value,
                    "evidence": [{"page_number": 1}],
                }
                for key, value in values.items()
            },
        }
    )


@pytest.fixture
def environment(tmp_path, monkeypatch):
    corpus = tmp_path / "independent-synthetic-corpus"
    (corpus / "inputs").mkdir(parents=True)
    (corpus / "private-labels").mkdir()
    image = io.BytesIO()
    Image.new("RGB", (100, 100), "white").save(image, format="PNG")
    records = []
    for i in range(12):
        identity = f"dev-{i + 1:03}"
        payload = (
            pdf()
            if i == 0
            else pdf(pages=2, blank_second=True)
            if i == 1
            else image.getvalue()
            if i == 2
            else f"invalid PDF {i}".encode()
        )
        sha = b.digest(payload)
        source = f"inputs/{sha}.{'png' if i == 2 else 'pdf'}"
        (corpus / source).write_bytes(payload)
        label = synthetic_label(identity, sha)
        (corpus / f"private-labels/{identity}.json").write_bytes(label)
        records.append(
            {
                "record_id": identity,
                "family": f"dev-{'abcd'[i % 4]}",
                "split": "development",
                "source_format": "png" if i == 2 else "native_pdf",
                "document_type": "invoice",
                "observable_labels_sha256": b.digest(label),
                "source": {"path": source, "sha256": sha, "byte_count": len(payload)},
            }
        )
    manifest = {
        "schema_version": "extract-fixtures-v1",
        "label_version": "observable-labels-v1",
        "records": records,
        "smoke_record_ids": [r["record_id"] for r in records[:10]],
        "fault_payloads": [],
    }
    (corpus / "faults").mkdir()
    for name, payload in (
        ("malformed-json", b"not-json"),
        ("missing-keys", b"{}"),
        ("truncated-json", b'{"a":'),
    ):
        path = f"faults/{name}.txt"
        (corpus / path).write_bytes(payload)
        manifest["fault_payloads"].append(
            {"path": path, "sha256": b.digest(payload), "byte_count": len(payload)}
        )
    data = b.encoded(manifest)
    (corpus / "manifest.json").write_bytes(data)
    (corpus / "READY").write_text(b.digest(data) + "\n")
    reference = tmp_path / "synthetic-reference.json"
    reference.write_bytes(data)
    monkeypatch.setattr(b, "code_identity", lambda: "synthetic-test-code;not-corpus-evidence")
    return corpus, reference, load_profile(ROOT / "configs/extract-rules.toml")


def test_native_mvp_and_all_case_driver_then_separate_frozen_scoring(
    environment, tmp_path, monkeypatch
):
    corpus, reference, profile = environment
    reads = []
    original = b.read_file

    def observed(root, name, maximum=b.MAX_RECORD):
        reads.append(name)
        return original(root, name, maximum)

    monkeypatch.setattr(b, "read_file", observed)
    run = tmp_path / "run"
    receipt, exit_code = b.extract(corpus, run, profile, reference=reference)
    assert exit_code == 1 and receipt["execution_complete"] is True
    assert receipt["prediction_count"] == receipt["intended_case_count"] == 12
    assert receipt["smoke_case_count"] == 10
    assert len(list((run / "faults").iterdir())) == 3
    for name, sha256 in receipt["files"].items():
        assert b.digest((run / name).read_bytes()) == sha256
        assert (run / name).stat().st_mode & 0o777 == 0o400
    assert not any("label" in name for name in reads)
    # These labels could even be unreadable to the extraction context; only prepare needs them.
    outcomes = json.loads((run / "outcomes.json").read_bytes())
    assert [o["state"] for o in outcomes[:3]] == ["succeeded", "failed", "failed"]
    assert outcomes[1]["error_code"] == outcomes[2]["error_code"] == "no_usable_text"
    assert len([o for o in outcomes if o["state"] == "execution_error"]) == 9
    saved = json.loads((run / "predictions.json").read_bytes())
    assert len(saved) == 12 and saved[0]["execution_kind"] == "real_adapter"
    candidate = CandidateExtraction.model_validate_json(b.encoded(saved[0]["candidate"]))
    assert candidate.printed_total.value == "999.00" and candidate.printed_tax.value == "0.00"
    assert len(candidate.line_items) == 2 and candidate.proposal_only
    assert candidate.line_items[0].description.value == candidate.line_items[1].description.value
    document_id, attempt_id = UUID(outcomes[0]["document_id"]), UUID(outcomes[0]["attempt_id"])
    with Workbench(run / "journal.sqlite", run / "artifacts", (profile,)) as service:
        assert (
            service.document(document_id)["source"]["content_sha256"] == saved[0]["source_sha256"]
        )
        snapshot = service.inspect_attempt(attempt_id)
        assert snapshot["candidate"] == candidate.model_dump(mode="json")
        assert snapshot["approval_available"] is False
        reference_id = b.digest(
            b.encoded(candidate.printed_total.evidence[0].model_dump(mode="json"))
        )
        evidence = service.evidence(attempt_id, reference_id)
        assert evidence["reference_id"] == reference_id
        png, page = service.preview(attempt_id, 1)
        bitmap = Image.open(io.BytesIO(png))
        assert bitmap.size == (page.geometry.bitmap_width, page.geometry.bitmap_height)
    with pytest.raises(FileExistsError):
        b.extract(corpus, run, profile, reference=reference)
    bundle = tmp_path / "bundle"
    preparation = b.prepare(corpus, run, bundle, profile, reference=reference)
    assert preparation["case_count"] == 12 and any("private-labels" in name for name in reads)
    assert (bundle / "predictions.json").read_bytes() == (run / "predictions.json").read_bytes()
    dataset = ScoreDataset.model_validate_json((bundle / "dataset.json").read_bytes())
    assert len(dataset.cases) == 12 and sum(c.smoke for c in dataset.cases) == 10
    projection = json.loads((bundle / "projection.json").read_bytes())
    assert projection["source_kind_counts"] == {"native": 11, "scanned": 1, "mixed": 0}
    assert len(projection["labels"]) == 12
    with pytest.raises(FileExistsError):
        b.prepare(corpus, run, bundle, profile, reference=reference)
    for split, count in (("dev", 12), ("smoke", 10)):
        report_root = tmp_path / f"report-{split}"
        evaluated, code = evaluate_saved(bundle, report_root, split, profile)
        assert code == 1 and evaluated["case_count"] == count
        assert evaluated["quality_gate"] == "not_assessed"
        assert evaluated["expected_error_checks"] == []
        report = json.loads((report_root / f"{evaluated['report_artifact_id']}.json").read_bytes())
        assert report["semantic_evidence_support"] is None
        assert len(report["cases"]) == count
        assert sum(c["result"]["exact_document_correct"] for c in report["cases"]) == 1


def test_cancelled_batch_retains_denominator_without_fabricated_attempts(environment, tmp_path):
    corpus, reference, profile = environment
    cancelled = threading.Event()
    cancelled.set()
    run = tmp_path / "cancelled"
    receipt, code = b.extract(corpus, run, profile, reference=reference, cancelled=cancelled)
    assert code == 130 and receipt["execution_complete"] is False
    assert receipt["prediction_count"] == 0 and len(receipt["unpredicted_case_ids"]) == 12
    assert json.loads((run / "predictions.json").read_bytes()) == []
    assert all(
        o == {"case_id": f"dev-{i + 1:03}", "state": "not_executed"}
        for i, o in enumerate(json.loads((run / "outcomes.json").read_bytes()))
    )
    bundle = tmp_path / "cancelled-bundle"
    b.prepare(corpus, run, bundle, profile, reference=reference)
    evaluated, exit_code = evaluate_saved(bundle, tmp_path / "cancelled-report", "dev", profile)
    assert exit_code == 1 and evaluated["case_count"] == 12


@pytest.mark.parametrize("uncertain", [False, True])
def test_cancellation_after_publication_preserves_history_without_forging_predictions(
    environment, tmp_path, monkeypatch, uncertain
):
    corpus, reference, profile = environment
    cancelled = threading.Event()
    original = Workbench.process

    def stop_after_first(service, *args, **kwargs):
        result = original(service, *args, **kwargs)
        cancelled.set()
        if uncertain:
            raise b.fail(
                "publication_outcome_unknown",
                document_id=result.attempt.document_id,
                attempt_id=result.attempt.attempt_id,
            )
        return result

    monkeypatch.setattr(Workbench, "process", stop_after_first)
    run = tmp_path / "interrupted-run"
    ready, code = b.extract(corpus, run, profile, reference=reference, cancelled=cancelled)
    assert code == 130 and ready["execution_complete"] is False
    assert ready["prediction_count"] == (0 if uncertain else 1)
    assert len(ready["unpredicted_case_ids"]) == (12 if uncertain else 11)
    outcomes = json.loads((run / "outcomes.json").read_bytes())
    assert len(outcomes) == 12 and all(o["state"] == "not_executed" for o in outcomes[1:])
    with Workbench(run / "journal.sqlite", run / "artifacts", (profile,)) as service:
        snapshot = service.inspect_attempt(UUID(outcomes[0]["attempt_id"]))
        assert snapshot["attempt"]["state"] == "succeeded" and snapshot["candidate"] is not None
    assert outcomes[0]["state"] == ("execution_error" if uncertain else "succeeded")
    b.prepare(corpus, run, tmp_path / "interrupted-bundle", profile, reference=reference)


@pytest.mark.parametrize(
    "fault",
    [
        "hash",
        "source_join",
        "prediction_identity",
        "label",
        "duplicate_prediction",
        "missing_record",
        "unpredicted",
    ],
)
def test_preparation_rejects_corrupt_joins_and_labels(environment, tmp_path, fault):
    corpus, reference, profile = environment
    cancelled = threading.Event()
    cancelled.set()
    run = tmp_path / "run"
    b.extract(corpus, run, profile, reference=reference, cancelled=cancelled)
    ready = json.loads((run / "READY.json").read_bytes())
    if fault == "label":
        target = corpus / "private-labels/dev-001.json"
        target.write_bytes(b"{}")
    elif fault == "missing_record":
        del ready["files"]["configuration.json"]
    elif fault == "unpredicted":
        ready["unpredicted_case_ids"] = []
    elif fault in {"hash", "source_join"}:
        target = run / "source-inputs.json"
        target.chmod(0o600)
        target.write_bytes(b"[]")
        if fault == "source_join":
            ready["files"]["source-inputs.json"] = b.digest(b"[]")
    else:
        # Fully valid failed prediction, then break the outer case/code join or duplicate it.
        value = {
            "case_id": "dev-999" if fault == "prediction_identity" else "dev-001",
            "source_sha256": json.loads((run / "source-inputs.json").read_bytes())[0]["sha256"],
            "configuration_sha256": profile.configuration_sha256,
            "code_identity": ready["code_identity"],
            "mode": "rules",
            "execution_kind": "real_adapter",
            "document_id": None,
            "attempt_id": None,
            "state": "failed",
            "candidate": None,
            "error": b.fail("synthetic_failure").failure.model_dump(mode="json"),
            "duration": None,
            "usage": {"input_tokens": None, "output_tokens": None},
            "trace_artifact_ids": [],
            "version_manifest": b.pipeline_manifest(profile, ROOT).model_dump(mode="json"),
        }
        payload = b.encoded([value] * (2 if fault == "duplicate_prediction" else 1))
        target = run / "predictions.json"
        target.chmod(0o600)
        target.write_bytes(payload)
        ready["files"]["predictions.json"] = b.digest(payload)
    target = run / "READY.json"
    target.chmod(0o600)
    target.write_bytes(b.encoded(ready))
    with pytest.raises(ValueError):
        b.prepare(corpus, run, tmp_path / "invalid-bundle", profile, reference=reference)
    assert not (tmp_path / "invalid-bundle").exists()
