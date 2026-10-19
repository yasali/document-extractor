"""Public interface contracts on owned disposable storage; no corpus labels/providers."""

import io
import json
import os
import signal
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from reportlab.pdfgen import canvas

from extraction_workbench.api import Workbench, create_app
from extraction_workbench.artifacts import ArtifactStore
from extraction_workbench.cli import main
from extraction_workbench.config import load_profile
from extraction_workbench.storage import journal_engine
from extraction_workbench.worker import OwnedWorker, OwnershipLock

ROOT = Path(__file__).resolve().parents[2]
ORIGIN = "http://127.0.0.1:8001"


def pdf(blank_second=False):
    stream = io.BytesIO()
    doc = canvas.Canvas(stream, pagesize=(600, 800), invariant=1)
    for blank in [False, True] if blank_second else [False]:
        if not blank:
            doc.setFont("Helvetica", 10)
            for n, value in enumerate(
                [
                    "Invoice INV-301",
                    "Vendor: Interface Tools",
                    "Date: 2026-10-19",
                    "Currency: USD",
                    "Subtotal: 20.00",
                    "Tax: 0.00",
                    "Total: 999.00",
                ]
            ):
                doc.drawString(40, 760 - 25 * n, value)
            for value, x in [
                ("Description", 40),
                ("Qty", 300),
                ("Unit Price", 380),
                ("Amount", 480),
            ]:
                doc.drawString(x, 540, value)
            for value, x in [("Steel bolt", 40), ("2", 310), ("10.00", 400), ("20.00", 500)]:
                doc.drawString(x, 510, value)
        doc.showPage()
    doc.save()
    return stream.getvalue()


@pytest.fixture
def workbench(tmp_path):
    path = tmp_path / "journal.sqlite"
    engine = journal_engine(path)
    config = Config(str(ROOT / "alembic.ini"))
    with engine.begin() as connection:
        config.attributes["connection"] = connection
        command.upgrade(config, "head")
    engine.dispose()
    with ArtifactStore(tmp_path / "files", create=True):
        pass
    profile = load_profile(ROOT / "configs/extract-rules.toml")
    with Workbench(path, tmp_path / "files", (profile,), project_root=ROOT) as service:
        yield service


@pytest.fixture
def client(workbench):
    with TestClient(
        create_app(workbench, port=8001, nonce="test-session"), base_url=ORIGIN
    ) as session:
        session.headers.update({"origin": ORIGIN, "x-workbench-nonce": "test-session"})
        yield session


def upload(client, data=None):
    return client.post(
        "/api/documents", files={"file": ("source.pdf", pdf() if data is None else data)}
    )


def wait_result(client, attempt_id):
    end = time.monotonic() + 15
    while time.monotonic() < end:
        result = client.get(f"/api/attempts/{attempt_id}")
        assert result.status_code == 200
        payload = result.json()
        if payload["attempt"]["state"] not in {"created", "running"}:
            return payload
        time.sleep(0.02)
    pytest.fail("owned test attempt did not finish")


def test_cli_help_and_doctor_are_read_only(tmp_path):
    for args in [
        ("--help",),
        ("doctor",),
        ("doctor", "--config", str(ROOT / "configs/extract-rules.toml")),
    ]:
        run = subprocess.run(
            [sys.executable, "-m", "extraction_workbench.cli", *args],
            cwd=tmp_path,
            capture_output=True,
            text=True,
            timeout=10,
        )
        assert run.returncode == 0, run.stderr
    assert not list(tmp_path.iterdir())
    run = subprocess.run(
        [
            sys.executable,
            "-c",
            'import sys; from extraction_workbench.cli import main; main(["doctor"]); '
            'assert "extraction_workbench.storage" not in sys.modules',
        ],
        cwd=tmp_path,
        capture_output=True,
        timeout=10,
    )
    assert run.returncode == 0


@pytest.mark.parametrize("command", ["review", "export", "recover", "compare"])
def test_future_commands_rejected(command, capsys):
    assert main([command]) == 2
    assert capsys.readouterr().err


def test_missing_runtime_does_not_create_database(tmp_path, capsys):
    db = tmp_path / "missing.sqlite"
    assert (
        main(
            [
                "inspect",
                "--document",
                str(uuid4()),
                "--database",
                str(db),
                "--artifacts",
                str(tmp_path / "absent"),
            ]
        )
        == 3
    )
    assert not db.exists() and not (tmp_path / "absent").exists()
    assert "Traceback" not in capsys.readouterr().err


def test_received_ids_and_history(client):
    first, second = upload(client), upload(client)
    assert first.status_code == second.status_code == 201
    a, b = first.json(), second.json()
    assert a["state"] == "received"
    assert a["source"]["content_sha256"] == b["source"]["content_sha256"]
    assert a["document"]["document_id"] != b["document"]["document_id"]
    doc = client.get("/api/documents/" + a["document"]["document_id"]).json()
    assert doc["attempts"] == []
    assert doc["proposal_only"] is True and doc["approval_available"] is False


@pytest.mark.parametrize(
    "data,code,status",
    [(b"garbage", "unsupported_media", 415), (b"%PDF-corrupt", "corrupt_document", 422)],
)
def test_rejected_container_safe(client, data, code, status):
    response = upload(client, data)
    assert response.status_code == status
    failure = response.json()
    assert failure["code"] == code and failure["document_id"] is None
    assert set(failure) == {
        "code",
        "message",
        "stage",
        "document_id",
        "attempt_id",
        "page_number",
        "unit_id",
        "limit_name",
        "configured_limit",
        "observed_value",
        "retryable",
    }
    assert "garbage" not in response.text


@pytest.mark.parametrize(
    "headers,status",
    [
        ({"host": "evil.example"}, 403),
        ({"origin": "https://evil.example"}, 403),
        ({"origin": "null"}, 403),
        ({"x-workbench-nonce": "bad"}, 403),
        ({"host": "127.0.0.1:8002"}, 403),
    ],
)
def test_browser_guards(client, headers, status):
    response = client.post("/api/documents", headers=headers, files={"file": ("x.pdf", pdf())})
    assert response.status_code == status


def test_nonce_required_and_safe_bootstrap(client):
    client.headers.pop("x-workbench-nonce")
    assert upload(client).status_code == 403
    report = client.get("/api/capabilities")
    assert report.status_code == 200 and report.json()["session_nonce"] == "test-session"
    assert report.headers["x-content-type-options"] == "nosniff"
    assert "access-control-allow-origin" not in report.headers
    assert client.get("/health").json() == {"responsive": True}


@pytest.mark.parametrize(
    "path",
    [
        "/api/documents/not-a-uuid",
        "/api/attempts/not-a-uuid",
        "/api/attempts/" + str(uuid4()),
        "/api/documents/" + str(uuid4()),
    ],
)
def test_unknown_or_invalid_identity(client, path):
    response = client.get(path)
    assert response.status_code in {404, 422}
    assert "code" in response.json() and "input" not in response.json()


def test_actual_native_api_and_evidence(client, workbench, tmp_path):
    received = upload(client).json()
    doc = received["document"]["document_id"]
    response = client.post(
        f"/api/documents/{doc}/attempts", json={"profile_id": "extract-rules-v1"}
    )
    assert response.status_code == 202, response.text
    start = response.json()
    identity = UUID(start["attempt_id"])
    assert workbench.journal.get_attempt(identity) is not None
    assert response.headers["location"] == f"/api/attempts/{identity}"
    result = wait_result(client, identity)
    assert result["attempt"]["state"] == "succeeded", result
    assert result["candidate"]["printed_total"]["value"] == "999.00"
    assert result["proposal_only"] and not result["approval_available"]
    page = client.get(f"/api/attempts/{identity}/pages/1/preview")
    assert page.status_code == 200 and page.content.startswith(b"\x89PNG")
    assert int(page.headers["x-preview-width"]) > 0
    ref = next(iter(result["evidence_references"]))
    evidence = client.get(f"/api/attempts/{identity}/evidence/{ref}")
    assert evidence.status_code == 200, evidence.text
    assert "raw_text" in evidence.json()
    assert client.get(f"/api/attempts/{identity}/pages/2/preview").status_code == 404
    assert client.get(f"/api/attempts/{identity}/evidence/{'0' * 64}").status_code == 404
    (tmp_path / "api-native-receipt.json").write_text(json.dumps(result, indent=2))


def test_failed_second_page_and_explicit_retry(client):
    doc = upload(client, pdf(True)).json()["document"]["document_id"]
    first = client.post(
        f"/api/documents/{doc}/attempts", json={"profile_id": "extract-rules-v1"}
    ).json()
    result = wait_result(client, first["attempt_id"])
    assert result["attempt"]["state"] == "failed" and result["candidate"] is None
    assert [p["state"] for p in result["pages"]] == ["observed", "failed"]
    second = client.post(
        f"/api/documents/{doc}/attempts",
        json={"profile_id": "extract-rules-v1", "retry_of_attempt_id": first["attempt_id"]},
    )
    assert second.status_code == 202
    assert second.json()["attempt_id"] != first["attempt_id"]
    assert (
        wait_result(client, second.json()["attempt_id"])["attempt"]["retry_of_attempt_id"]
        == first["attempt_id"]
    )


def test_busy_does_not_create_attempt(client, workbench):
    doc = upload(client).json()["document"]["document_id"]
    with OwnershipLock(workbench.pipeline.lock_path):
        response = client.post(
            f"/api/documents/{doc}/attempts", json={"profile_id": "extract-rules-v1"}
        )
    assert response.status_code == 409
    assert workbench.journal.history(UUID(doc)) == ()


@pytest.mark.parametrize(
    "body",
    [
        {"profile_id": "../../secret"},
        {"profile_id": "extract-rules-v1", "extra": "no"},
        {"profile_id": "extract-rules-v1", "date_convention": "invalid"},
        {"profile_id": "extract-rules-v1", "retry_of_attempt_id": str(uuid4())},
    ],
)
def test_bad_process_request(client, body):
    doc = upload(client).json()["document"]["document_id"]
    assert client.post(f"/api/documents/{doc}/attempts", json=body).status_code == 422
    assert client.get("/api/documents/" + doc).json()["attempts"] == []


def test_no_milestone_routes(client):
    for path in [
        "/review",
        "/export",
        "/recover",
        "/api/approve",
        "/api/export",
        "/api/recover",
        "/",
    ]:
        assert client.post(path).status_code in {404, 405}


def test_actual_cli_native(workbench, tmp_path, capsys):
    path = tmp_path / "operator.pdf"
    path.write_bytes(pdf())
    common = ["--database", str(workbench.database), "--artifacts", str(workbench.artifact_root)]
    assert main(["ingest", "--file", str(path), *common]) == 0
    received = json.loads(capsys.readouterr().out)
    doc = received["document"]["document_id"]
    assert (
        main(
            [
                "process",
                "--document",
                doc,
                "--config",
                str(ROOT / "configs/extract-rules.toml"),
                *common,
            ]
        )
        == 0
    )
    lines = [json.loads(s) for s in capsys.readouterr().out.splitlines()]
    assert lines[0]["attempt_id"] == lines[-1]["attempt"]["attempt_id"]
    assert main(["inspect", "--document", doc, *common]) == 0
    assert json.loads(capsys.readouterr().out)["attempts"][0]["state"] == "succeeded"


class PausedWorker(OwnedWorker):
    """Owned slow process gives the HTTP poll and cancellation checks an observable interval."""

    def __init__(self, marker):
        self.marker = marker

    def _command(self, arguments):
        script = (
            "import os,time; from pathlib import Path; "
            f"Path({str(self.marker)!r}).write_text(str(os.getpid())); time.sleep(20)"
        )
        return (sys.executable, "-c", script, *arguments)


def test_polling_is_responsive_and_shutdown_reaps(client, workbench, tmp_path):
    marker = tmp_path / "owned-worker.pid"
    workbench.pipeline.worker = PausedWorker(marker)
    doc = upload(client).json()["document"]["document_id"]
    response = client.post(
        f"/api/documents/{doc}/attempts", json={"profile_id": "extract-rules-v1"}
    )
    assert response.status_code == 202
    identity = UUID(response.json()["attempt_id"])
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        pages = workbench.pages(identity)
        if pages and pages[0].state == "observing" and marker.exists():
            break
        time.sleep(0.01)
    else:
        pytest.fail("owned attempt never started page work")
    before = time.monotonic()
    assert client.get("/health").status_code == 200
    polled = client.get(f"/api/attempts/{identity}").json()
    assert polled["attempt"]["state"] == "running"
    assert time.monotonic() - before < 2
    assert (
        client.post(
            f"/api/documents/{doc}/attempts", json={"profile_id": "extract-rules-v1"}
        ).status_code
        == 409
    )
    workbench.stop()
    result = workbench.inspect_attempt(identity)
    assert result["attempt"]["state"] == "interrupted"
    assert result["attempt"]["reason"]["code"] == "attempt_interrupted"
    assert result["candidate"] is None
    with OwnershipLock(workbench.pipeline.lock_path):
        pass
    receipts = []
    for key in result["artifact_ids"]:
        metadata = workbench.journal.artifact_for_attempt(identity, UUID(key))
        if metadata.media_type == "application/json":
            value = json.loads(
                workbench.files.read_bytes(
                    UUID(key), lookup=workbench.journal.get_artifact, max_bytes=2_000_000
                )
            )
            if isinstance(value, list):
                receipts.extend(r for r in value if isinstance(r, dict) and "reaped" in r)
    assert receipts and int(marker.read_text()) in {r["pid"] for r in receipts}
    for receipt in receipts:
        assert receipt["reaped"] and receipt["terminated"]
        with pytest.raises(ProcessLookupError):
            os.kill(receipt["pid"], 0)


def test_cancelled_foreground_records_interruption(workbench):
    selected = workbench.default_profile
    receipt = workbench.ingest((pdf(),), "foreground.pdf")
    cancellation = threading.Event()
    result = workbench.process(
        receipt.document.document_id,
        selected,
        cancelled=cancellation,
        on_started=lambda _: cancellation.set(),
    )
    assert result.attempt.state == "interrupted" and result.candidate is None
    assert result.attempt.reason.code == "attempt_interrupted"


def test_pre_record_start_failure_is_503(client, workbench, monkeypatch):
    def broken(*args, **kwargs):
        raise OSError("private secret path")

    monkeypatch.setattr(workbench.journal, "create_attempt", broken)
    doc = upload(client).json()["document"]["document_id"]
    response = client.post(
        f"/api/documents/{doc}/attempts", json={"profile_id": "extract-rules-v1"}
    )
    assert response.status_code == 503
    assert "secret" not in response.text
    assert workbench.journal.history(UUID(doc)) == ()


def test_profile_conventions_are_frozen_and_cross_retry_rejected(client, workbench):
    doc = upload(client).json()["document"]["document_id"]
    other = upload(client).json()["document"]["document_id"]
    original = workbench.default_profile.configuration_sha256
    response = client.post(
        f"/api/documents/{doc}/attempts",
        json={
            "profile_id": "extract-rules-v1",
            "number_convention": "decimal_comma",
            "date_convention": "dmy",
            "currencies": [{"code": "USD", "minor_units": 2}],
        },
    )
    assert response.status_code == 202, response.text
    identity = response.json()["attempt_id"]
    wait_result(client, identity)
    assert workbench.default_profile.configuration_sha256 == original
    assert workbench.journal.get_attempt(UUID(identity)).configuration_sha256 != original
    response = client.post(
        f"/api/documents/{other}/attempts",
        json={"profile_id": "extract-rules-v1", "retry_of_attempt_id": identity},
    )
    assert response.status_code == 422


def test_transport_bounds_enforce_actual_bytes(client, workbench):
    profile = workbench.default_profile
    workbench.default_profile = profile.model_copy(
        update={"limits": profile.limits.model_copy(update={"max_upload_bytes": 500})}
    )
    response = upload(client, b"x" * 501)
    assert response.status_code == 413
    assert response.json()["limit_name"] == "max_upload_bytes"
    assert response.json()["configured_limit"] == 500 and response.json()["observed_value"] == 501
    response = client.post(
        "/api/documents",
        content=iter([b"x" * 40000, b"y" * 40000]),
        headers={"content-type": "multipart/form-data; boundary=x"},
    )
    assert response.status_code == 413, response.text
    assert response.json()["limit_name"] == "http_body_bytes"


def test_json_extra_files_and_fields_rejected(client):
    assert (
        client.post(
            "/api/documents", files=[("file", ("a.pdf", pdf())), ("file", ("b.pdf", pdf()))]
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/documents", files={"file": ("x.pdf", pdf())}, data={"path": "/etc/passwd"}
        ).status_code
        == 422
    )
    doc = upload(client).json()["document"]["document_id"]
    assert client.post(f"/api/documents/{doc}/attempts", content=b"x" * 16385).status_code == 413
    response = client.post(
        f"/api/documents/{doc}/attempts",
        json={"profile_id": "extract-rules-v1", "config": "/etc/passwd"},
    )
    assert response.status_code == 422


def test_evidence_cross_attempt_is_not_resolved(client):
    ids = []
    for _ in range(2):
        doc = upload(client).json()["document"]["document_id"]
        attempt = client.post(
            f"/api/documents/{doc}/attempts", json={"profile_id": "extract-rules-v1"}
        ).json()["attempt_id"]
        ids.append((attempt, wait_result(client, attempt)))
    reference = next(iter(ids[0][1]["evidence_references"]))
    assert client.get(f"/api/attempts/{ids[1][0]}/evidence/{reference}").status_code == 404


def test_native_unavailable_model_profile_exits_3(tmp_path, capsys):
    assert main(["doctor", "--config", str(ROOT / "configs/extract-model.toml")]) == 3
    assert json.loads(capsys.readouterr().out)["model"]["available"] is False
    assert (
        main(["process", "--document", str(uuid4()), "--config", str(tmp_path / "bad.toml")]) == 2
    )
    assert "Traceback" not in capsys.readouterr().err


def test_fixtures_cli_scopes_generation(monkeypatch, capsys, tmp_path):
    from extraction_workbench import fixtures

    calls = []

    def generate(config, output, **kwargs):
        calls.append((config, output, kwargs))
        return {"records": [None] * 12}

    monkeypatch.setattr(fixtures, "generate", generate)
    assert main(["fixtures", "--split", "dev"]) == 0
    assert json.loads(capsys.readouterr().out)["case_count"] == 12
    assert calls[0][1].is_relative_to(ROOT / "var")
    assert main(["fixtures", "--split", "dev", "--output", str(tmp_path / "outside")]) == 2
    assert len(calls) == 1


def _evaluation_bundle(tmp_path, profile, state="failed", smoke=True):
    import hashlib

    from extraction_workbench.evaluation import (
        ExpectedCase,
        ScoreDataset,
        ScoreDocument,
        ScoreField,
    )

    root = tmp_path / "saved"
    (root / "labels").mkdir(parents=True)
    empty = ScoreField(value=None, status="missing")
    expected = ScoreDocument(
        document_type="invoice",
        vendor_name=empty,
        document_number=empty,
        document_date=empty,
        currency=empty,
        printed_subtotal=empty,
        printed_tax=empty,
        printed_total=empty,
        line_items=(),
    )
    label = expected.model_dump_json().encode()
    label_hash = hashlib.sha256(label).hexdigest()
    (root / "labels" / f"{label_hash}.json").write_bytes(label)
    case = ExpectedCase(
        case_id="fabricated-one",
        source_sha256="a" * 64,
        family="fabricated",
        source_kind="native",
        smoke=smoke,
        label_version="observable-labels-v1",
        label_sha256=label_hash,
        expected=expected,
    )
    cases = [case.model_dump(mode="json")]
    dataset_hash = hashlib.sha256(
        json.dumps(cases, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    ).hexdigest()
    dataset = ScoreDataset(dataset_sha256=dataset_hash, cases=(case,))
    (root / "dataset.json").write_text(dataset.model_dump_json())
    (root / "predictions.json").write_text(
        json.dumps(
            [
                {
                    "case_id": case.case_id,
                    "source_sha256": "a" * 64,
                    "configuration_sha256": profile.configuration_sha256,
                    "code_identity": "fabricated-interface-test",
                    "mode": "rules",
                    "execution_kind": "simulated",
                    "document_id": None,
                    "attempt_id": None,
                    "state": state,
                    "candidate": None,
                    "error": {
                        "code": "provider_unavailable"
                        if state == "unavailable"
                        else "controlled_fault",
                        "message": "Controlled synthetic fault",
                        "stage": "test",
                        "document_id": None,
                        "attempt_id": None,
                        "page_number": None,
                        "unit_id": None,
                        "limit_name": None,
                        "configured_limit": None,
                        "observed_value": None,
                        "retryable": False,
                    },
                    "duration": None,
                    "usage": {"input_tokens": None, "output_tokens": None},
                    "trace_artifact_ids": [],
                    "version_manifest": {
                        "pipeline_id": "b" * 64,
                        "identities": [
                            {"component": "test", "version": "fabricated", "content_sha256": None}
                        ],
                    },
                }
            ]
        )
    )
    manifest = {
        "version": "extract-saved-eval-v1",
        "dataset_file_sha256": hashlib.sha256((root / "dataset.json").read_bytes()).hexdigest(),
        "predictions_file_sha256": hashlib.sha256(
            (root / "predictions.json").read_bytes()
        ).hexdigest(),
        "configuration_sha256": profile.configuration_sha256,
        "code_identity": "fabricated-interface-test",
        "mode": "rules",
    }
    (root / "manifest.json").write_text(json.dumps(manifest))
    return root


@pytest.mark.parametrize("state,expected_exit", [("failed", 1), ("unavailable", 3)])
def test_eval_preserves_saved_failures_and_denominators(
    workbench, tmp_path, state, expected_exit, capsys
):
    root = _evaluation_bundle(tmp_path, workbench.default_profile, state)
    output = tmp_path / "report"
    assert (
        main(
            [
                "eval",
                "--split",
                "smoke",
                "--config",
                str(ROOT / "configs/extract-rules.toml"),
                "--input",
                str(root),
                "--output",
                str(output),
            ]
        )
        == expected_exit
    )
    receipt = json.loads(capsys.readouterr().out)
    assert receipt["case_count"] == 1 and receipt["quality_gate"] == "not_assessed"
    report = json.loads((output / f"{receipt['report_artifact_id']}.json").read_text())
    assert len(report["cases"]) == 1 and report["cases"][0]["result"]["state"] == state
    assert report["real_adapter_successes"] == 0
    assert report["semantic_evidence_support"] is None
    assert (output / "READY.json").exists()
    assert (
        main(
            [
                "eval",
                "--split",
                "smoke",
                "--config",
                str(ROOT / "configs/extract-rules.toml"),
                "--input",
                str(root),
                "--output",
                str(output),
            ]
        )
        != 0
    )


@pytest.mark.parametrize("mutation", ["hash", "profile", "label", "missing"])
def test_eval_rejects_invalid_bundles(workbench, tmp_path, mutation):
    root = _evaluation_bundle(tmp_path, workbench.default_profile)
    if mutation == "hash":
        (root / "predictions.json").write_text("[]")
    elif mutation == "profile":
        manifest = json.loads((root / "manifest.json").read_text())
        manifest["configuration_sha256"] = "0" * 64
        (root / "manifest.json").write_text(json.dumps(manifest))
    elif mutation == "label":
        next((root / "labels").glob("*.json")).write_text("{}")
    else:
        (root / "dataset.json").unlink()
    assert (
        main(
            [
                "eval",
                "--split",
                "dev",
                "--config",
                str(ROOT / "configs/extract-rules.toml"),
                "--input",
                str(root),
                "--output",
                str(tmp_path / "report"),
            ]
        )
        != 0
    )
    assert not (tmp_path / "report/READY.json").exists()


def test_owned_loopback_server_and_occupied_port(workbench):
    import httpx

    with socket.socket() as owner:
        owner.bind(("127.0.0.1", 0))
        owner.listen()
        port = owner.getsockname()[1]
        args = [
            sys.executable,
            "-m",
            "extraction_workbench.cli",
            "serve",
            "--port",
            str(port),
            "--database",
            str(workbench.database),
            "--artifacts",
            str(workbench.artifact_root),
        ]
        occupied = subprocess.run(args, capture_output=True, text=True, timeout=10)
        assert occupied.returncode == 1 and "port_unavailable" in occupied.stderr
    process = subprocess.Popen(
        args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=True
    )
    try:
        end = time.monotonic() + 10
        with httpx.Client(trust_env=False, timeout=0.5) as session:
            while time.monotonic() < end:
                if process.poll() is not None:
                    pytest.fail("owned API server exited before readiness")
                try:
                    response = session.get(f"http://127.0.0.1:{port}/health")
                    if response.status_code == 200:
                        break
                except httpx.HTTPError:
                    pass
                time.sleep(0.02)
            else:
                pytest.fail("owned API did not become responsive")
            assert response.json() == {"responsive": True}
            assert (
                session.get(
                    f"http://127.0.0.1:{port}/health", headers={"host": "evil.test"}
                ).status_code
                == 403
            )
        process.send_signal(signal.SIGINT)
        process.wait(timeout=10)
        assert process.returncode in {0, 130}
    finally:
        if process.poll() is None:
            os.killpg(process.pid, signal.SIGTERM)
            try:
                process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait(timeout=3)
        process.communicate(timeout=1)


@pytest.mark.parametrize("format,media", [("PNG", "image/png"), ("JPEG", "image/jpeg")])
def test_image_container_acceptance_is_received_only(client, format, media):
    from PIL import Image

    stream = io.BytesIO()
    Image.new("RGB", (120, 100), "white").save(stream, format=format)
    response = upload(client, stream.getvalue())
    assert response.status_code == 201, response.text
    assert response.json()["source"]["detected_media_type"] == media
    assert response.json()["state"] == "received"
    assert "candidate" not in response.json()


def test_ingress_inclusive_byte_and_pixel_limits(client, workbench):
    from PIL import Image

    data = pdf()
    profile = workbench.default_profile
    workbench.default_profile = profile.model_copy(
        update={"limits": profile.limits.model_copy(update={"max_upload_bytes": len(data)})}
    )
    assert upload(client, data).status_code == 201
    workbench.default_profile = profile.model_copy(
        update={"limits": profile.limits.model_copy(update={"max_pixel_side": 99})}
    )
    stream = io.BytesIO()
    Image.new("RGB", (100, 100), "white").save(stream, format="PNG")
    response = upload(client, stream.getvalue())
    assert response.status_code == 413, response.text
    assert response.json()["code"] == "pixel_limit_exceeded"


def test_missing_saved_result_is_retained_in_report(workbench, tmp_path, capsys):
    import hashlib

    root = _evaluation_bundle(tmp_path, workbench.default_profile)
    (root / "predictions.json").write_text("[]")
    manifest = json.loads((root / "manifest.json").read_text())
    manifest["predictions_file_sha256"] = hashlib.sha256(b"[]").hexdigest()
    (root / "manifest.json").write_text(json.dumps(manifest))
    output = tmp_path / "missing-report"
    assert (
        main(
            [
                "eval",
                "--split",
                "dev",
                "--config",
                str(ROOT / "configs/extract-rules.toml"),
                "--input",
                str(root),
                "--output",
                str(output),
            ]
        )
        == 1
    )
    receipt = json.loads(capsys.readouterr().out)
    report = json.loads((output / f"{receipt['report_artifact_id']}.json").read_text())
    assert len(report["cases"]) == 1
    assert report["cases"][0]["saved_prediction_sha256"] is None


@pytest.mark.parametrize("expected,exit_code", [("controlled_fault", 0), ("different_error", 1)])
def test_expected_fault_checks_preserve_failed_extraction(
    workbench, tmp_path, capsys, expected, exit_code
):
    root = _evaluation_bundle(tmp_path, workbench.default_profile)
    manifest = json.loads((root / "manifest.json").read_text())
    manifest["expected_errors"] = {"fabricated-one": expected}
    (root / "manifest.json").write_text(json.dumps(manifest))
    output = tmp_path / "expected-report"
    assert (
        main(
            [
                "eval",
                "--split",
                "dev",
                "--config",
                str(ROOT / "configs/extract-rules.toml"),
                "--input",
                str(root),
                "--output",
                str(output),
            ]
        )
        == exit_code
    )
    receipt = json.loads(capsys.readouterr().out)
    assert receipt["scorer_exit_code"] == 1
    assert receipt["expected_error_checks"][0]["passed"] is (exit_code == 0)
    report = json.loads((output / f"{receipt['report_artifact_id']}.json").read_text())
    assert report["cases"][0]["result"]["state"] == "failed"
    assert report["quality_gate"] == "not_assessed"


def test_operator_sigint_retains_interrupted_attempt(workbench, tmp_path):
    import selectors
    import sqlite3

    source = tmp_path / "cancel.pdf"
    source.write_bytes(pdf())
    doc = workbench.ingest((source.read_bytes(),), "cancel.pdf").document.document_id
    script = (
        "import sys; from extraction_workbench.worker import OwnedWorker; "
        "OwnedWorker._command=lambda self,args: "
        '(sys.executable,"-c","import time; time.sleep(20)",*args); '
        "from extraction_workbench.cli import main; raise SystemExit(main(sys.argv[1:]))"
    )
    args = [
        sys.executable,
        "-c",
        script,
        "process",
        "--document",
        str(doc),
        "--config",
        str(ROOT / "configs/extract-rules.toml"),
        "--database",
        str(workbench.database),
        "--artifacts",
        str(workbench.artifact_root),
    ]
    process = subprocess.Popen(
        args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=True
    )
    try:
        with selectors.DefaultSelector() as selector:
            selector.register(process.stdout, selectors.EVENT_READ)
            assert selector.select(10), "owned CLI did not announce its attempt"
            start = json.loads(process.stdout.readline())
        process.send_signal(signal.SIGINT)
        out, err = process.communicate(timeout=10)
        assert process.returncode == 130, err
        saved = workbench.journal.get_attempt(UUID(start["attempt_id"]))
        assert saved.state == "interrupted" and saved.reason.code == "attempt_interrupted"
        assert workbench.journal.get_candidate(saved.attempt_id) is None
        with OwnershipLock(workbench.pipeline.lock_path):
            pass
        connection = sqlite3.connect(f"file:{workbench.database}?mode=ro", uri=True)
        try:
            assert connection.execute("SELECT count(*) FROM candidates").fetchone() == (0,)
        finally:
            connection.close()
    finally:
        if process.poll() is None:
            os.killpg(process.pid, signal.SIGKILL)
            process.wait(timeout=3)
        process.communicate(timeout=1)


@pytest.mark.parametrize("wrong", [False, True])
def test_eval_completed_report_keeps_wrong_values_scored(workbench, tmp_path, capsys, wrong):
    import hashlib
    import runpy

    from extraction_workbench.evaluation import ScoreDataset, ScoreField

    # Reuse only the already frozen, explicitly fabricated public test-record constructor.
    factory = runpy.run_path(str(ROOT / "tests/unit/test_scoring.py"))
    root = _evaluation_bundle(tmp_path, workbench.default_profile)
    dataset = ScoreDataset.model_validate_json((root / "dataset.json").read_bytes())
    case = dataset.cases[0]
    proposed = (
        case.expected.model_copy(
            update={"vendor_name": ScoreField(value="Wrong vendor", status="extracted")}
        )
        if wrong
        else case.expected
    )
    prediction = factory["prediction"](
        expected_case=case,
        doc=proposed,
        configuration_sha256=workbench.default_profile.configuration_sha256,
        code_identity="fabricated-interface-test",
    )
    payload = json.dumps([prediction.model_dump(mode="json")]).encode()
    (root / "predictions.json").write_bytes(payload)
    manifest = json.loads((root / "manifest.json").read_text())
    manifest["predictions_file_sha256"] = hashlib.sha256(payload).hexdigest()
    (root / "manifest.json").write_text(json.dumps(manifest))
    output = tmp_path / "completed-report"
    assert (
        main(
            [
                "eval",
                "--split",
                "smoke",
                "--config",
                str(ROOT / "configs/extract-rules.toml"),
                "--input",
                str(root),
                "--output",
                str(output),
            ]
        )
        == 0
    )
    receipt = json.loads(capsys.readouterr().out)
    report = json.loads((output / f"{receipt['report_artifact_id']}.json").read_text())
    assert report["cases"][0]["result"]["exact_document_correct"] is (not wrong)
    assert report["unsupported_fills"] == int(wrong)
    assert report["quality_gate"] == "not_assessed" and report["real_adapter_successes"] == 0


def test_source_metadata_remains_inert(client):
    filename = "<script>alert(1)</script>.pdf"
    response = client.post("/api/documents", files={"file": (filename, pdf())})
    assert response.status_code == 201
    doc = response.json()["document"]["document_id"]
    result = client.get("/api/documents/" + doc)
    assert result.json()["document"]["original_filename"] == filename
    assert result.headers["content-type"].startswith("application/json")
    assert result.headers["x-content-type-options"] == "nosniff"


def test_cli_busy_exit_has_no_new_attempt(workbench, capsys):
    doc = workbench.ingest((pdf(),), "busy.pdf").document.document_id
    with OwnershipLock(workbench.pipeline.lock_path):
        assert (
            main(
                [
                    "process",
                    "--document",
                    str(doc),
                    "--config",
                    str(ROOT / "configs/extract-rules.toml"),
                    "--database",
                    str(workbench.database),
                    "--artifacts",
                    str(workbench.artifact_root),
                ]
            )
            == 4
        )
    assert json.loads(capsys.readouterr().err)["code"] == "processing_busy"
    assert workbench.journal.history(doc) == ()
