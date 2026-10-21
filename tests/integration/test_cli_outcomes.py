"""CLI outcome contracts on synthetic/disposable roots; no real OCR/model or corpus."""

import hashlib
import importlib.metadata
import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from test_interfaces import PausedWorker, pdf
from test_interfaces import workbench as workbench

from extraction_workbench import api, cli
from extraction_workbench.pipeline import NativePipeline
from extraction_workbench.worker import OwnershipLock

ROOT = Path(__file__).resolve().parents[2]
RULES = ROOT / "configs/extract-rules.toml"
MODEL = ROOT / "configs/extract-model.toml"
SECRET = "T033_FAKE_PRIVATE_MARKER"


def runtime_args(service):
    return ["--database", str(service.database), "--artifacts", str(service.artifact_root)]


def state(service):
    with service.journal.engine.connect() as c:
        attempts = c.exec_driver_sql("SELECT record FROM attempts ORDER BY rowid").scalars().all()
        documents = c.exec_driver_sql("SELECT record FROM documents ORDER BY rowid").scalars().all()
        artifacts = c.exec_driver_sql("SELECT record FROM artifacts ORDER BY rowid").scalars().all()
    return (
        attempts,
        documents,
        artifacts,
        {
            str(p.relative_to(service.artifact_root)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in service.artifact_root.rglob("*")
            if p.is_file()
        },
    )


@pytest.mark.parametrize(
    "arguments",
    [
        ["process"],
        ["process", "--document", "not-a-uuid", "--config", "absent.toml"],
        ["ingest"],
        ["inspect", "--document", "not-a-uuid"],
        ["serve", "--port", "text"],
        ["review"],
        ["export"],
        ["recover"],
        ["process", "--unknown"],
    ],
)
def test_usage_errors_do_not_enter_execution(arguments, monkeypatch, capsys, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(cli, "_execute", lambda _: pytest.fail("invalid usage entered execution"))
    assert cli.main(arguments) == 2
    output = capsys.readouterr()
    assert not output.out and "usage:" in output.err and "Traceback" not in output.err
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize(
    "arguments",
    [
        ["doctor", "--config", "absent.toml"],
        ["process", "--document", str(uuid4()), "--config", "absent.toml"],
        ["serve", "--port", "0"],
        ["serve", "--port", "65536"],
    ],
)
def test_invalid_configuration_does_not_open_runtime(arguments, monkeypatch, capsys, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(api, "Workbench", lambda *a, **k: pytest.fail("bad config opened runtime"))
    assert cli.main(arguments) == 2
    output = capsys.readouterr()
    assert not output.out and json.loads(output.err)["code"] in {
        "invalid_configuration",
        "invalid_port",
    }
    assert "Traceback" not in output.err and not list(tmp_path.iterdir())


@pytest.mark.parametrize("package", ["pdfplumber", "pypdfium2", "pillow"])
def test_required_native_capability_fails_before_runtime(package, monkeypatch, capsys, tmp_path):
    original = cli.importlib.metadata.version

    def version(name):
        if name == package:
            raise importlib.metadata.PackageNotFoundError(name)
        return original(name)

    monkeypatch.setattr(cli.importlib.metadata, "version", version)
    opened = []

    def forbidden(*a, **k):
        opened.append(True)
        raise RuntimeError(SECRET)

    monkeypatch.setattr(api, "Workbench", forbidden)
    code = cli.main(
        [
            "process",
            "--document",
            str(uuid4()),
            "--config",
            str(RULES),
            "--database",
            str(tmp_path / "absent.sqlite"),
            "--artifacts",
            str(tmp_path / "files"),
        ]
    )
    assert code == 3
    output = capsys.readouterr()
    assert json.loads(output.err)["code"] == "provider_unavailable"
    assert not output.out and not opened and SECRET not in output.err
    assert not list(tmp_path.iterdir())


def test_unavailable_model_mode_fails_before_runtime(monkeypatch, capsys, tmp_path):
    opened = []

    def forbidden(*a, **k):
        opened.append(True)
        raise RuntimeError(SECRET)

    monkeypatch.setattr(api, "Workbench", forbidden)
    assert (
        cli.main(
            [
                "process",
                "--document",
                str(uuid4()),
                "--config",
                str(MODEL),
                "--database",
                str(tmp_path / "absent.sqlite"),
                "--artifacts",
                str(tmp_path / "files"),
            ]
        )
        == 3
    )
    output = capsys.readouterr()
    assert json.loads(output.err)["code"] == "provider_unavailable" and not opened
    assert not output.out and not list(tmp_path.iterdir())


@pytest.mark.parametrize("missing", [None, "pdfplumber", "pypdfium2", "pillow"])
def test_doctor_required_native_status_is_read_only(missing, monkeypatch, capsys, tmp_path):
    original = cli.importlib.metadata.version

    def version(name):
        if name == missing:
            raise importlib.metadata.PackageNotFoundError(name)
        return original(name)

    monkeypatch.setattr(cli.importlib.metadata, "version", version)
    monkeypatch.setattr(api, "Workbench", lambda *a, **k: pytest.fail("doctor opened runtime"))
    monkeypatch.chdir(tmp_path)
    assert cli.main(["doctor", "--config", str(RULES)]) == (3 if missing else 0)
    output = capsys.readouterr()
    report = json.loads(output.out)
    assert not output.err and report["native"]["installed"] == (missing is None)
    assert report["ocr"]["available"] is False and report["model"]["available"] is False
    assert report["quality_gate"] == "not_assessed" and report["approval_available"] is False
    assert not list(tmp_path.iterdir())


def test_doctor_model_report_is_metadata_not_inference(monkeypatch, capsys, tmp_path):
    # Declared asset reads are allowed; no provider import/call or journal is allowed.
    import builtins

    real_import = builtins.__import__

    def guarded(name, *args, **kwargs):
        if name.startswith(("extraction_workbench.adapters", "extraction_workbench.storage")):
            pytest.fail("doctor entered a runtime/provider")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", guarded)
    monkeypatch.chdir(tmp_path)
    assert cli.main(["doctor", "--config", str(MODEL)]) == 3
    output = capsys.readouterr()
    report = json.loads(output.out)
    assert not output.err and report["model"] == {"available": False, "compatibility": "unverified"}
    assert report["profile"]["provider_readiness"] == "unverified"
    assert all("path" not in a for a in report["assets"])
    assert not list(tmp_path.iterdir())


def test_help_remains_standard_library_only(tmp_path):
    script = """import builtins,sys
real=builtins.__import__
def guard(name,*a,**k):
 blocked=('fastapi','pydantic','sqlalchemy','extraction_workbench.config','extraction_workbench.api')
 if name.startswith(blocked): raise AssertionError(name)
 return real(name,*a,**k)
builtins.__import__=guard
from extraction_workbench.cli import main
raise SystemExit(main(['--help']))
"""
    result = subprocess.run(
        [sys.executable, "-c", script], cwd=tmp_path, capture_output=True, text=True, timeout=10
    )
    assert result.returncode == 0 and "Local document extraction workbench" in result.stdout
    assert not result.stderr and not list(tmp_path.iterdir())


@pytest.mark.parametrize("blank,expected", [(False, 0), (True, 1)])
def test_process_and_inspect_have_distinct_outcome_meanings(
    workbench, tmp_path, capsys, blank, expected
):
    source = tmp_path / "input.pdf"
    data = pdf(blank)
    source.write_bytes(data)
    common = runtime_args(workbench)
    assert cli.main(["ingest", "--file", str(source), *common]) == 0
    received = json.loads(capsys.readouterr().out)
    doc = received["document"]["document_id"]
    assert cli.main(["process", "--document", doc, "--config", str(RULES), *common]) == expected
    output = capsys.readouterr()
    lines = [json.loads(x) for x in output.out.splitlines()]
    result = lines[-1]
    first = lines[0]["attempt_id"]
    assert not output.err and result["attempt"]["attempt_id"] == first
    assert result["proposal_only"] and not result["approval_available"]
    assert result["attempt"]["state"] == ("failed" if blank else "succeeded")
    assert (result["candidate"] is None) == blank
    before = state(workbench)
    assert cli.main(["inspect", "--document", doc, "--attempt", first, *common]) == 0
    output = capsys.readouterr()
    inspection = json.loads(output.out)
    assert (
        not output.err
        and inspection["inspection"]["attempt"]["state"] == result["attempt"]["state"]
    )
    assert state(workbench) == before and source.read_bytes() == data
    assert len(workbench.journal.history(UUID(doc))) == 1


def test_rejected_container_exit_preserves_existing_history(workbench, tmp_path, capsys):
    received = workbench.ingest((pdf(),), "old.pdf")
    bad = tmp_path / "bad.pdf"
    bad.write_bytes((SECRET + " not a PDF").encode())
    before = state(workbench)
    assert cli.main(["ingest", "--file", str(bad), *runtime_args(workbench)]) == 1
    output = capsys.readouterr()
    error = json.loads(output.err)
    assert not output.out and error["code"] == "unsupported_media"
    assert SECRET not in output.err and "Traceback" not in output.err
    assert state(workbench) == before and workbench.journal.get_document(
        received.document.document_id
    )


def test_busy_exit_and_bad_retry_preserve_terminal_attempt(workbench, capsys):
    receipt = workbench.ingest((pdf(True),), "failed.pdf")
    old = workbench.process(receipt.document.document_id, workbench.default_profile)
    common = [
        "process",
        "--document",
        str(receipt.document.document_id),
        "--config",
        str(RULES),
        *runtime_args(workbench),
    ]
    before = state(workbench)
    with OwnershipLock(workbench.pipeline.lock_path):
        assert cli.main(common) == 4
    output = capsys.readouterr()
    assert not output.out and json.loads(output.err)["code"] == "processing_busy"
    assert state(workbench) == before
    assert cli.main([*common, "--retry-of", str(uuid4())]) == 2
    assert json.loads(capsys.readouterr().err)["code"] == "invalid_retry"
    assert state(workbench) == before
    assert workbench.journal.get_attempt(old.attempt.attempt_id) == old.attempt


def cancelled_child(marker, arguments):
    class SlowPipeline(NativePipeline):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self.worker = PausedWorker(marker)

    api.NativePipeline = SlowPipeline
    return cli.main(arguments)


def cancel_owned_process(service, document_id, marker):
    arguments = [
        "process",
        "--document",
        str(document_id),
        "--config",
        str(RULES),
        *runtime_args(service),
    ]
    process = subprocess.Popen(
        [sys.executable, str(Path(__file__).resolve()), "--cancel-child", str(marker), *arguments],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        start_new_session=True,
    )
    try:
        deadline = time.monotonic() + 12
        while not marker.exists():
            if process.poll() is not None:
                stdout, stderr = process.communicate(timeout=1)
                raise AssertionError((process.returncode, stdout, stderr))
            if time.monotonic() > deadline:
                raise AssertionError("owned cancellation helper did not start")
            time.sleep(0.02)
        process.send_signal(signal.SIGINT)
        stdout, stderr = process.communicate(timeout=15)
        return process.returncode, stdout, stderr
    finally:
        if process.poll() is None:
            os.killpg(process.pid, signal.SIGKILL)
            process.communicate(timeout=3)


def test_real_cli_sigint_retains_owned_worker_interruption(workbench, tmp_path):
    receipt = workbench.ingest((pdf(),), "cancel.pdf")
    code, stdout, stderr = cancel_owned_process(
        workbench, receipt.document.document_id, tmp_path / "helper.pid"
    )
    assert code == 130 and not stderr
    result = json.loads(stdout.splitlines()[-1])
    assert result["attempt"]["state"] == "interrupted" and result["candidate"] is None
    assert result["attempt"]["reason"]["code"] == "attempt_interrupted"
    assert result["workers"] and all(r["reaped"] and r["terminated"] for r in result["workers"])
    assert len(workbench.journal.history(receipt.document.document_id)) == 1
    assert (
        workbench.journal.get_attempt(UUID(result["attempt"]["attempt_id"])).state == "interrupted"
    )
    with pytest.raises(ProcessLookupError):
        os.kill(int((tmp_path / "helper.pid").read_text()), 0)


@pytest.mark.parametrize("asset_state", ["hash_matches", "hash_mismatch", "unavailable"])
def test_matching_assets_do_not_certify_provider_readiness(
    asset_state, tmp_path, monkeypatch, capsys
):
    from extraction_workbench import config

    data = b"independent synthetic tokenizer metadata"
    profile = config.load_profile(MODEL).model_dump(mode="json")
    for number, asset in enumerate(profile["model"]["assets"]):
        path = tmp_path / ("asset-" + str(number))
        if asset_state != "unavailable":
            path.write_bytes(data)
        asset["path"] = str(path)
        asset["sha256"] = hashlib.sha256(
            data if asset_state == "hash_matches" else b"different"
        ).hexdigest()
    selected = config.ProcessingProfile.model_validate_json(json.dumps(profile))
    monkeypatch.setattr(config, "load_profile", lambda _: selected)
    before = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in tmp_path.iterdir()}
    assert cli.main(["doctor", "--config", str(MODEL)]) == 3
    output = capsys.readouterr()
    report = json.loads(output.out)
    assert not output.err and {a["state"] for a in report["assets"]} == {asset_state}
    assert (
        report["model"]["available"] is False and report["model"]["compatibility"] == "unverified"
    )
    assert str(tmp_path) not in output.out
    assert before == {
        p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in tmp_path.iterdir()
    }


def outcome_drill(output):
    """Run a finite synthetic matrix; retain genuine CLI outputs, not corpus scores."""
    output = output.resolve()
    output.mkdir(mode=0o700)  # retain partial/failed packs; never overwrite an existing root
    lifecycle = workbench.__wrapped__(output)
    service = next(lifecycle)
    cases = []
    expected_plan = [
        ("doctor", 0),
        ("ingest-native", 0),
        ("process-native", 0),
        ("ingest-invalid", 1),
        ("invalid-config", 2),
        ("unavailable-model-mode", 3),
        ("busy", 4),
        ("ingest-incomplete", 0),
        ("process-incomplete", 1),
        ("inspect-incomplete", 0),
        ("ingest-cancellation", 0),
        ("cancel", 130),
        ("review-unsupported", 2),
        ("export-unsupported", 2),
        ("recover-unsupported", 2),
    ]
    (output / "plan.json").write_text(
        json.dumps(
            dict(
                version="extract-cli-outcome-plan-v1",
                expected_cases=expected_plan,
                extraction_quality="not_assessed",
                providers="native_only; cancellation uses an inert owned helper",
            ),
            sort_keys=True,
            indent=2,
        )
        + "\n"
    )
    try:

        def save(name, arguments, expected, result):
            code, stdout, stderr = result
            (output / (name + ".stdout.txt")).write_text(stdout)
            (output / (name + ".stderr.txt")).write_text(stderr)
            record = dict(
                name=name,
                arguments=arguments,
                expected_exit=expected,
                exit_code=code,
                passed=code == expected,
            )
            cases.append(record)
            (output / "outcomes.json").write_text(
                json.dumps(cases, sort_keys=True, indent=2) + "\n"
            )
            print(f"{name}: exit {code} (expected {expected})", flush=True)
            assert code == expected, record
            return stdout, stderr

        def run(name, arguments, expected):
            result = subprocess.run(
                [sys.executable, "-m", "extraction_workbench.cli", *arguments],
                capture_output=True,
                text=True,
                timeout=25,
                cwd=output,
            )
            return save(
                name, arguments, expected, (result.returncode, result.stdout, result.stderr)
            )

        common = runtime_args(service)
        native = output / "native.pdf"
        native.write_bytes(pdf())
        incomplete = output / "incomplete.pdf"
        incomplete.write_bytes(pdf(True))
        invalid = output / "invalid.pdf"
        invalid.write_bytes(b"independent invalid synthetic container")
        run("doctor", ["doctor", "--config", str(RULES)], 0)
        out, _ = run("ingest-native", ["ingest", "--file", str(native), *common], 0)
        first = json.loads(out)["document"]["document_id"]
        run("process-native", ["process", "--document", first, "--config", str(RULES), *common], 0)
        preserved = service.journal.history(UUID(first))
        assert len(preserved) == 1 and preserved[0].state == "succeeded"
        run("ingest-invalid", ["ingest", "--file", str(invalid), *common], 1)
        run(
            "invalid-config",
            ["process", "--document", first, "--config", str(output / "absent.toml"), *common],
            2,
        )
        run(
            "unavailable-model-mode",
            ["process", "--document", first, "--config", str(MODEL), *common],
            3,
        )
        with OwnershipLock(service.pipeline.lock_path):
            run("busy", ["process", "--document", first, "--config", str(RULES), *common], 4)
        assert service.journal.history(UUID(first)) == preserved
        out, _ = run("ingest-incomplete", ["ingest", "--file", str(incomplete), *common], 0)
        failed = json.loads(out)["document"]["document_id"]
        out, _ = run(
            "process-incomplete",
            ["process", "--document", failed, "--config", str(RULES), *common],
            1,
        )
        failed_result = json.loads(out.splitlines()[-1])
        failed_attempt = failed_result["attempt"]["attempt_id"]
        assert failed_result["candidate"] is None and failed_result["attempt"]["state"] == "failed"
        out, _ = run(
            "inspect-incomplete",
            ["inspect", "--document", failed, "--attempt", failed_attempt, *common],
            0,
        )
        assert json.loads(out)["inspection"]["attempt"]["state"] == "failed"
        out, _ = run("ingest-cancellation", ["ingest", "--file", str(native), *common], 0)
        cancelled = json.loads(out)["document"]["document_id"]
        args = ["process", "--document", cancelled, "--config", str(RULES), *common]
        result = cancel_owned_process(service, UUID(cancelled), output / "owned-helper.pid")
        out, _ = save("cancel", args, 130, result)
        cancel_result = json.loads(out.splitlines()[-1])
        assert (
            cancel_result["attempt"]["state"] == "interrupted"
            and cancel_result["candidate"] is None
        )
        assert cancel_result["workers"] and all(x["reaped"] for x in cancel_result["workers"])
        for name in ["review", "export", "recover"]:
            run(name + "-unsupported", [name], 2)
        assert [(c["name"], c["expected_exit"]) for c in cases] == expected_plan
        assert service.journal.history(UUID(first)) == preserved
        with service.journal.engine.connect() as connection:
            artifacts = [
                json.loads(x)
                for x in connection.exec_driver_sql("SELECT record FROM artifacts").scalars()
            ]
            for artifact in artifacts:
                b = (service.artifact_root / artifact["internal_locator"]).read_bytes()
                assert (
                    len(b) == artifact["byte_count"]
                    and hashlib.sha256(b).hexdigest() == artifact["content_sha256"]
                )
            assert connection.exec_driver_sql("PRAGMA integrity_check").scalar_one() == "ok"
            assert not connection.exec_driver_sql("PRAGMA foreign_key_check").all()
            assert connection.exec_driver_sql("SELECT count(*) FROM attempts").scalar_one() == 3
            assert connection.exec_driver_sql("SELECT count(*) FROM candidates").scalar_one() == 1
        with pytest.raises(ProcessLookupError):
            os.kill(int((output / "owned-helper.pid").read_text()), 0)
        files = {
            p.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in output.iterdir()
            if p.is_file() and p.suffix in {".json", ".txt", ".pdf"}
        }
        ready = dict(
            version="extract-cli-outcomes-v1",
            case_count=len(cases),
            all_expected_exits=True,
            proposal_only=True,
            approval_available=False,
            quality_gate="not_assessed",
            files=files,
            verified_registered_artifacts=len(artifacts),
            attempt_states=["succeeded", "failed", "interrupted"],
            code_sha256=hashlib.sha256(
                (ROOT / "src/extraction_workbench/cli.py").read_bytes()
            ).hexdigest(),
            support_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            lock_sha256=hashlib.sha256((ROOT / "uv.lock").read_bytes()).hexdigest(),
        )
        (output / "READY.json").write_text(json.dumps(ready, sort_keys=True, indent=2) + "\n")
        print(
            json.dumps(
                {
                    "case_count": len(cases),
                    "all_expected_exits": True,
                    "quality_gate": "not_assessed",
                    "output": str(output),
                }
            ),
            flush=True,
        )
        return ready
    finally:
        lifecycle.close()


def test_saved_outcome_drill_retains_all_exits_and_original_history(tmp_path):
    ready = outcome_drill(tmp_path / "new-pack")
    assert ready["case_count"] == 15 and ready["all_expected_exits"]
    assert ready["attempt_states"] == ["succeeded", "failed", "interrupted"]
    for name, digest in ready["files"].items():
        assert hashlib.sha256((tmp_path / "new-pack" / name).read_bytes()).hexdigest() == digest
    with pytest.raises(FileExistsError):
        outcome_drill(tmp_path / "new-pack")


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--cancel-child":
        raise SystemExit(cancelled_child(Path(sys.argv[2]), sys.argv[3:]))
    import argparse

    parser = argparse.ArgumentParser(description="T033 finite synthetic CLI outcome drill")
    parser.add_argument("--drill", required=True, type=Path)
    outcome_drill(parser.parse_args().drill)
