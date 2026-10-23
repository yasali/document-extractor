"""The opt-in reviewed path is reachable through the local browser API."""

import json
from pathlib import Path

from fastapi.testclient import TestClient
from test_audited_baseline import context as context
from test_interfaces import wait_result
from test_stacked_pipeline import stacked_pdf

from extraction_workbench.api import Workbench, create_app
from extraction_workbench.cli import main
from extraction_workbench.pipeline import RobustAuditedRoutedPipeline


def test_serve_rejects_partial_ocr_selection_before_storage(tmp_path, capsys):
    assert (
        main(
            [
                "serve",
                "--native-layout",
                "stacked-v2",
                "--ocr-audit",
                str(tmp_path / "missing"),
                "--database",
                str(tmp_path / "journal.sqlite"),
                "--artifacts",
                str(tmp_path / "artifacts"),
            ]
        )
        == 2
    )
    assert json.loads(capsys.readouterr().err)["code"] == "invalid_ocr_audit_selection"
    assert not (tmp_path / "journal.sqlite").exists()


def test_browser_upload_and_process_use_reviewed_pipeline(context):
    profile, audit, journal, files, _ = context
    database = Path(journal.engine.url.database)
    with Workbench(database, files.root, (profile,)) as service:
        service.pipeline = RobustAuditedRoutedPipeline(service.journal, service.files, audit=audit)
        with TestClient(
            create_app(service, port=8001, nonce="test-session"),
            base_url="http://127.0.0.1:8001",
        ) as client:
            client.headers.update(
                {"origin": "http://127.0.0.1:8001", "x-workbench-nonce": "test-session"}
            )
            page = client.get("/")
            assert page.status_code == 200
            assert "Native text and reviewed local OCR are enabled" in page.text
            assert client.get("/api/capabilities").json()["processing_mode"] == (
                "audited-native-and-ocr"
            )
            receipt = client.post("/api/documents", files={"file": ("invoice.pdf", stacked_pdf())})
            assert receipt.status_code == 201, receipt.text
            document_id = receipt.json()["document"]["document_id"]
            assert (
                "native text and reviewed local OCR" in client.get(f"/documents/{document_id}").text
            )
            started = client.post(
                f"/api/documents/{document_id}/attempts",
                json={"profile_id": profile.profile_id},
            )
            assert started.status_code == 202, started.text
            result = wait_result(client, started.json()["attempt_id"])
            assert result["attempt"]["state"] == "succeeded", result["attempt"]["reason"]
            assert result["candidate"]["printed_total"]["value"] == "999.00"
            assert result["proposal_only"] is True and result["approval_available"] is False
            versions = result["attempt"]["version_manifest"]["identities"]
            assert any(
                item["component"] == "code" and service.pipeline.pipeline_version in item["version"]
                for item in versions
            )
