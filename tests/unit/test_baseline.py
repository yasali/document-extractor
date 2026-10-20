"""Independent observable labels/manifests; never read the generated development labels."""

import copy
import json
import os
from pathlib import Path
from types import SimpleNamespace

import pytest

from extraction_workbench import baseline as b
from extraction_workbench.config import load_profile
from extraction_workbench.evaluation import ROW_ROLES

ROOT = Path(__file__).resolve().parents[2]


def label():
    values = {
        "document_type": "invoice",
        "vendor_name": "Independent Office",
        "document_number": "TEST-001",
        "document_date": "2026-10-19",
        "currency": "USD",
        "printed_subtotal": "40.00",
        "printed_tax": "0.00",
        "printed_total": "999.00",
    }
    for i in range(2):
        values.update(
            {
                f"line_items.{i}.{role}": value
                for role, value in zip(
                    ROW_ROLES, ("Duplicate item", "2", "10.00", "20.00"), strict=True
                )
            }
        )
    return {
        "schema_version": "observable-labels-v1",
        "record_id": "dev-001",
        "source_sha256": "a" * 64,
        "row_count": 2,
        "fields": {
            role: {
                "value": value,
                "status": "extracted",
                "raw_text": value,
                "evidence": [{"page": 1, "box": [0.1, 0.1, 0.5, 0.2]}],
            }
            for role, value in values.items()
        },
    }


def corpus(tmp_path):
    root = tmp_path / "corpus"
    (root / "inputs").mkdir(parents=True)
    records = []
    for i in range(12):
        payload = f"independent source {i}".encode()
        name = f"inputs/{i}.pdf"
        (root / name).write_bytes(payload)
        records.append(
            {
                "record_id": f"dev-{i + 1:03}",
                "split": "development",
                "family": "dev-a",
                "source_format": "native_pdf",
                "document_type": "invoice",
                "source": {"path": name, "sha256": b.digest(payload), "byte_count": len(payload)},
                "observable_labels_sha256": "a" * 64,
            }
        )
    manifest = {
        "schema_version": "extract-fixtures-v1",
        "label_version": "observable-labels-v1",
        "records": records,
        "smoke_record_ids": [r["record_id"] for r in records[:10]],
        "fault_payloads": [],
    }
    reference = tmp_path / "reference.json"
    publish(root, reference, manifest)
    return root, reference, manifest


def publish(root, reference, manifest):
    payload = b.encoded(manifest)
    (root / "manifest.json").write_bytes(payload)
    (root / "READY").write_text(b.digest(payload) + "\n")
    reference.write_bytes(payload)


def test_projection_preserves_printed_zero_wrong_total_and_duplicate_rows():
    actual = b.project_label(b.encoded(label()), "dev-001", "a" * 64)
    assert actual.printed_tax.value == "0.00"
    assert actual.printed_total.value == "999.00"  # never recompute from row amounts
    assert [r.source_order for r in actual.line_items] == [0, 1]
    assert actual.line_items[0].description == actual.line_items[1].description


@pytest.mark.parametrize("status", ["missing", "ambiguous", "unreadable"])
def test_projection_preserves_unresolved_status(status):
    raw = label()
    raw["fields"]["printed_tax"] = {
        "value": None,
        "status": status,
        "raw_text": None if status != "ambiguous" else "1/2",
        "evidence": [] if status == "missing" else [{"page": 1}],
    }
    actual = b.project_label(b.encoded(raw), "dev-001", "a" * 64)
    assert actual.printed_tax.status == status and actual.printed_tax.value is None


@pytest.mark.parametrize(
    "mutation",
    [
        "record",
        "source",
        "version",
        "missing_role",
        "extra_role",
        "row_count",
        "type",
        "derived",
        "missing_value",
        "extracted_null",
        "absent_evidence",
        "absent_raw",
        "missing_with_evidence",
        "extra_key",
        "number_value",
    ],
)
def test_projection_rejects_instead_of_repairing(mutation):
    raw = label()
    field = raw["fields"]["printed_tax"]
    if mutation == "record":
        raw["record_id"] = "dev-002"
    elif mutation == "source":
        raw["source_sha256"] = "b" * 64
    elif mutation == "version":
        raw["schema_version"] = "future"
    elif mutation == "missing_role":
        del raw["fields"]["currency"]
    elif mutation == "extra_role":
        raw["fields"]["line_items.2.description"] = field
    elif mutation == "row_count":
        raw["row_count"] = 3
    elif mutation == "type":
        raw["fields"]["document_type"]["value"] = "receipt"
    elif mutation == "derived":
        field["status"] = "derived"
    elif mutation == "missing_value":
        field["status"] = "missing"
    elif mutation == "extracted_null":
        field["value"] = None
    elif mutation == "absent_evidence":
        field["evidence"] = []
    elif mutation == "absent_raw":
        field["raw_text"] = None
    elif mutation == "missing_with_evidence":
        field.update(status="missing", value=None, raw_text=None)
    elif mutation == "extra_key":
        raw["answer"] = "forbidden"
    elif mutation == "number_value":
        field["value"] = 0
    with pytest.raises(ValueError):
        b.project_label(b.encoded(raw), "dev-001", "a" * 64)


def test_source_only_projection_excludes_public_hints_and_labels(tmp_path):
    root, reference, original = corpus(tmp_path)
    manifest, _ = b.load_corpus(root, reference)
    actual = b.source_inputs(manifest)
    assert len(actual) == 12
    assert set(actual[0].model_dump()) == {"case_id", "path", "sha256", "byte_count"}
    assert original == manifest


@pytest.mark.parametrize(
    "mutation",
    [
        "ready",
        "reference",
        "duplicate_id",
        "duplicate_source",
        "smoke_count",
        "smoke_duplicate",
        "smoke_unknown",
        "split",
        "format",
        "case_count",
    ],
)
def test_corpus_membership_is_fail_closed(tmp_path, mutation):
    root, reference, manifest = corpus(tmp_path)
    if mutation == "duplicate_id":
        manifest["records"][1]["record_id"] = "dev-001"
    elif mutation == "duplicate_source":
        manifest["records"][1]["source"] = copy.deepcopy(manifest["records"][0]["source"])
    elif mutation == "smoke_count":
        manifest["smoke_record_ids"].pop()
    elif mutation == "smoke_duplicate":
        manifest["smoke_record_ids"][-1] = "dev-001"
    elif mutation == "smoke_unknown":
        manifest["smoke_record_ids"][-1] = "dev-999"
    elif mutation == "split":
        manifest["records"][0]["split"] = "held-out"
    elif mutation == "format":
        manifest["records"][0]["source_format"] = "unknown"
    elif mutation == "case_count":
        manifest["records"].pop()
    publish(root, reference, manifest)
    if mutation == "ready":
        (root / "READY").write_text("0" * 64 + "\n")
    if mutation == "reference":
        reference.write_bytes(b"{}")
    with pytest.raises(ValueError):
        b.load_corpus(root, reference)


@pytest.mark.parametrize("name", ["../secret", "/etc/passwd", "inputs/../../secret"])
def test_relative_reads_reject_escape(tmp_path, name):
    with pytest.raises(b.BaselineError, match="unsafe_path"):
        b.read_file(tmp_path, name)


def test_reads_reject_symlink_file_parent_and_fifo(tmp_path):
    (tmp_path / "real").mkdir()
    (tmp_path / "real/data").write_bytes(b"abc")
    (tmp_path / "link").symlink_to(tmp_path / "real", target_is_directory=True)
    (tmp_path / "file").symlink_to(tmp_path / "real/data")
    for name in ("link/data", "file"):
        with pytest.raises(b.BaselineError, match="unsafe_path"):
            b.read_file(tmp_path, name)
    os.mkfifo(tmp_path / "fifo")
    with pytest.raises(b.BaselineError, match="invalid_file"):
        b.read_file(tmp_path, "fifo")


def test_reads_enforce_inclusive_size_and_hash(tmp_path):
    (tmp_path / "data").write_bytes(b"abc")
    assert b.checked_file(tmp_path, "data", b.digest(b"abc"), 3) == b"abc"
    with pytest.raises(b.BaselineError, match="input_too_large"):
        b.read_file(tmp_path, "data", 2)
    with pytest.raises(b.BaselineError, match="hash_mismatch"):
        b.checked_file(tmp_path, "data", "0" * 64)


def test_new_output_never_adopts_existing_partial_or_input(tmp_path):
    root = b.new_root(tmp_path / "new", ())
    with pytest.raises(FileExistsError):
        b.new_root(root, ())
    for out in (root / "child", root, tmp_path):
        with pytest.raises(b.BaselineError, match="overlapping_output"):
            b.new_root(out, (root,))


def test_hash_failure_precedes_new_runtime_or_label_access(tmp_path, monkeypatch):
    root, reference, manifest = corpus(tmp_path)
    (root / manifest["records"][0]["source"]["path"]).write_bytes(b"changed")
    with pytest.raises(b.BaselineError, match="hash_mismatch"):
        b.extract(
            root,
            tmp_path / "run",
            load_profile(ROOT / "configs/extract-rules.toml"),
            reference=reference,
        )
    assert not (tmp_path / "run").exists()


def test_cli_invalid_output_does_not_touch_corpus(tmp_path, capsys):
    assert (
        b.main(
            [
                "extract",
                "--corpus",
                str(tmp_path / "does-not-exist"),
                "--output",
                str(tmp_path / "run"),
                "--config",
                "missing",
            ]
        )
        == 2
    )
    assert json.loads(capsys.readouterr().err)["error"] == "output_must_be_under_project_var"
    assert not (tmp_path / "run").exists()


@pytest.mark.parametrize("dirty,untracked", [(1, b""), (0, b"src/new.py"), (0, b"")])
def test_code_identity_binds_committed_clean_package(monkeypatch, dirty, untracked):
    monkeypatch.setattr(b.subprocess, "run", lambda *a, **k: SimpleNamespace(returncode=dirty))
    monkeypatch.setattr(
        b.subprocess, "check_output", lambda *a, **k: "a" * 40 if k.get("text") else untracked
    )
    if dirty or untracked:
        with pytest.raises(b.BaselineError, match="implementation_not_committed"):
            b.code_identity()
    else:
        actual = b.code_identity()
        assert actual.startswith("git:" + "a" * 40 + ";package:")
        assert len(actual.rsplit(":", 1)[-1]) == 64


@pytest.mark.parametrize("payload", [b"{", b"{}", b'{"a":'])
def test_malformed_output_is_simulated_contract_evidence_only(payload):
    with pytest.raises(ValueError):
        b.SavedPrediction.model_validate_json(payload)
