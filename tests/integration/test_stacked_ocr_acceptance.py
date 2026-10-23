"""Delegated current OCR qualification tooling; no label reads or implicit real inference."""

import hashlib
import json
from pathlib import Path

import pytest
from test_audited_baseline import context as context
from test_mixed_acceptance import history_check, inventory, write_collection
from test_stacked_pipeline import stacked_pdf

from extraction_workbench.audit_gate import AuditGateError
from extraction_workbench.cli import main
from extraction_workbench.ingestion import Ingester
from extraction_workbench.pipeline import AuditedStackedRoutedPipeline, PipelineError


def assemble(native, ocr, mixed, output):
    """Require current actual geometry/routing provenance; preserve every input byte."""
    entries, payloads, provenance = inventory(native, ocr, mixed)
    provenance["history"] = history_check()
    root = Path(__file__).resolve().parents[2]

    def sha(data):
        return hashlib.sha256(data).hexdigest()

    for name in ("ocr", "mixed"):
        assert provenance[name]["original_receipt"]["lock_sha256"] == sha(
            (root / "uv.lock").read_bytes()
        )
    assert provenance["ocr"]["original_receipt"]["code_sha256"] == sha(
        (root / "src/extraction_workbench/adapters/ocr.py").read_bytes()
    )
    for name in ("routing.py", "adapters/ocr.py"):
        assert provenance["mixed"]["original_receipt"]["code_sha256"][name] == sha(
            (root / "src/extraction_workbench" / name).read_bytes()
        )
    return write_collection(output, entries, payloads, provenance)


def test_audited_stacked_owned_native_publication(context):
    p, auth, journal, files, _ = context
    accepted = Ingester(files, journal, p.limits).ingest(
        (stacked_pdf(),), original_filename="new-layout.pdf"
    )
    result = AuditedStackedRoutedPipeline(journal, files, audit=auth).process(
        accepted.document.document_id, p
    )
    assert result.attempt.state == "succeeded", result.attempt.reason
    assert result.candidate.printed_total.value == "999.00"
    assert all(w.reaped and w.returncode == 0 for w in result.workers)
    assert "extract-audited-stacked-rules-v1" in next(
        i.version for i in result.attempt.version_manifest.identities if i.component == "code"
    )


def test_stale_review_prevents_attempt_creation(context):
    p, auth, journal, files, accepted = context
    Path(auth.review).unlink()
    with pytest.raises((PipelineError, AuditGateError)):
        AuditedStackedRoutedPipeline(journal, files, audit=auth).process(
            accepted.document.document_id, p
        )
    from sqlalchemy import text

    with journal.engine.connect() as connection:
        assert connection.scalar(text("select count(*) from attempts")) == 0


@pytest.mark.parametrize(
    "extras",
    [
        ["--ocr-review-sha256", "a" * 64],
        ["--ocr-audit", "/absent", "--ocr-review", "/absent", "--ocr-review-sha256", "a" * 64],
    ],
)
def test_cli_incomplete_or_legacy_ocr_selection_fails_before_storage(extras, tmp_path, capsys):
    root = Path(__file__).resolve().parents[2]
    assert (
        main(
            [
                "process",
                "--document",
                "00000000-0000-0000-0000-000000000001",
                "--config",
                str(root / "configs/extract-rules.toml"),
                "--database",
                str(tmp_path / "absent.sqlite"),
                "--artifacts",
                str(tmp_path / "absent"),
                *extras,
            ]
        )
        == 2
    )
    assert not (tmp_path / "absent.sqlite").exists()
    assert json.loads(capsys.readouterr().err)["code"] == "invalid_ocr_audit_selection"
