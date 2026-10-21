"""T031 disposable crash/ownership drills. Model/OCR helpers are inert test processes."""

import hashlib
import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path
from uuid import UUID

import pytest
import test_model_mapping as model_controls
import test_native_pipeline as native_controls
import test_page_routing as routing_controls
from sqlalchemy import event, text

from extraction_workbench.adapters import ocr, ollama
from extraction_workbench.artifacts import ArtifactError, ArtifactStore
from extraction_workbench.config import ProcessingProfile
from extraction_workbench.contracts import (
    Attempt,
    CandidateExtraction,
    Document,
    PageObservation,
    SourceObject,
)
from extraction_workbench.pipeline import (
    ModelMappingStage,
    NativePipeline,
    PipelineError,
    RoutedPipeline,
)
from extraction_workbench.provider_contracts import UnitDeclaration
from extraction_workbench.storage import Journal, journal_engine
from extraction_workbench.worker import OwnershipLock, WorkerError

ROOT = Path(__file__).resolve().parents[2]
native_environment = native_controls.environment
model_context = model_controls.context


def helper_script(lock, marker):
    # Inspect this test helper's own descriptors, never another process or document-selected path.
    return f"""import json,os,time
from pathlib import Path
lock=Path({str(lock)!r}).stat()
inherited=[]
for fd in range(3,256):
 try:
  info=os.fstat(fd)
  if (info.st_dev,info.st_ino)==(lock.st_dev,lock.st_ino): inherited.append(fd)
 except OSError: pass
Path({str(marker)!r}).write_text(json.dumps(dict(pid=os.getpid(),group=os.getpgrp(),parent=os.getppid(),inherited=inherited,inode=lock.st_ino)))
time.sleep(20)
"""


def supervisor(job_path):
    """Trusted subprocess-only entry point for these tests, never application/document code."""
    job = json.loads(job_path.read_text())
    engine = journal_engine(Path(job["root"]) / "journal.sqlite")
    journal = Journal(engine)
    settings = ProcessingProfile.model_validate_json(json.dumps(job["profile"]))
    with ArtifactStore(Path(job["root"]) / "files") as files:
        if job["kind"] == "model":
            ModelMappingStage(
                journal,
                files,
                compatibility_root=Path(job["proof"]),
                compatibility_source_revision="labelled-table-v2",
                identity=ollama.ModelIdentity.model_validate(job["identity"]),
                probe=ollama.ModelProbe(command=(sys.executable, "-c", job["helper"])),
            ).run(
                SourceObject.model_validate_json(json.dumps(job["source"])),
                Document.model_validate_json(json.dumps(job["document"])),
                Attempt.model_validate_json(json.dumps(job["attempt"])),
                tuple(
                    PageObservation.model_validate_json(json.dumps(p)) for p in job["observations"]
                ),
                tuple(
                    UnitDeclaration.model_validate_json(json.dumps(d)) for d in job["declarations"]
                ),
                settings,
                deadline=time.monotonic() + 15.0,
            )
        elif job["kind"] in {"native", "ocr"}:
            if job["kind"] == "ocr":

                class Probe(ocr.OCRProbe):
                    def _command(self, arguments):
                        return (sys.executable, "-c", job["helper"], *arguments)

                selected = RoutedPipeline(journal, files, ocr_probe=Probe())
            else:
                selected = NativePipeline(
                    journal, files, worker=native_controls.ScriptWorker(job["helper"])
                )
            selected.process(UUID(job["document_id"]), settings)
        else:
            crash_pipeline(job, journal, files, settings)


def crash_pipeline(job, journal, files, settings):
    """Exit only this owned supervisor at actual candidate rename/transaction boundaries."""
    import extraction_workbench.artifacts as artifacts

    state = {"candidate": False, "committing": False, "phase": job["kind"]}
    marker = Path(job["marker"])
    original_put, original_rename, original_publish = (
        files.put,
        artifacts.os.rename,
        journal.publish,
    )

    def die(code):
        marker.write_text(json.dumps(state))
        os._exit(code)

    def rename(*args, **kwargs):
        if state["candidate"]:
            state["directory"] = args[1]
            if job["kind"] == "before_rename":
                die(71)
        original_rename(*args, **kwargs)
        if state["candidate"] and job["kind"] == "after_rename":
            die(72)

    def put(*args, **kwargs):
        state["candidate"] = kwargs.get("kind") == "candidate"
        result = original_put(*args, **kwargs)
        if state["candidate"]:
            state["artifact"] = result.model_dump(mode="json")
        state["candidate"] = False
        return result

    def commit(connection):
        if state["committing"] and job["kind"] == "before_commit":
            die(73)

    def publish(*args, **kwargs):
        state["committing"] = True
        original_publish(*args, **kwargs)
        if job["kind"] == "after_commit":
            die(74)

    files.put, artifacts.os.rename, journal.publish = put, rename, publish
    event.listen(journal.engine, "commit", commit)
    NativePipeline(journal, files).process(
        UUID(job["document_id"]),
        settings,
        on_started=lambda attempt: state.update(attempt_id=str(attempt.attempt_id)),
    )


def spawn(job, root):
    path = root / "job.json"
    path.write_text(json.dumps(job))
    return subprocess.Popen(
        (
            sys.executable,
            "-c",
            "import sys;from pathlib import Path;sys.path.insert(0,sys.argv[1]);"
            "from test_attempt_faults import supervisor;supervisor(Path(sys.argv[2]))",
            str(Path(__file__).parent),
            str(path),
        ),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        start_new_session=True,
    )


def marker_when_ready(path, parent):
    end = time.monotonic() + 12.0
    while time.monotonic() < end:
        if path.exists():
            try:
                return json.loads(path.read_text())
            except json.JSONDecodeError:
                pass
        if parent.poll() is not None:
            diagnostic = parent.stderr.read().decode()[-1500:] if parent.stderr else ""
            pytest.fail("owned supervisor exited before its helper was ready: " + diagnostic)
        time.sleep(0.01)
    pytest.fail("finite owned-helper readiness deadline exceeded")


def acquire_after_exit(path):
    end = time.monotonic() + 4.0
    while True:
        owner = OwnershipLock(path)
        try:
            owner.__enter__()
            return owner
        except WorkerError as error:
            assert str(error) == "processing_busy" and time.monotonic() < end
            time.sleep(0.01)


@pytest.mark.parametrize("kind", ["native", "ocr", "model"])
def test_supervisor_death_preserves_worker_ownership_until_exclusive_recovery(
    tmp_path, request, kind
):
    if kind == "model":
        c = request.getfixturevalue("model_context")
        journal, files = c["journal"], c["files"]
        document = c["document"]
        settings = c["profile"]
        job = {k: c[k].model_dump(mode="json") for k in ("source", "document", "attempt")}
        job.update(
            identity=c["provider"].identity.model_dump(mode="json"),
            proof=str(c["stage"].compatibility_root),
            observations=[p.model_dump(mode="json") for p in c["observations"]],
            declarations=[d.model_dump(mode="json") for d in c["declarations"]],
        )
    else:
        environment = request.getfixturevalue("native_environment")
        journal, files, _ = environment
        settings = (
            routing_controls.profile(declared=True) if kind == "ocr" else native_controls.selected()
        )
        data = routing_controls.pdf(sparse=True) if kind == "ocr" else native_controls.pdf()
        accepted = native_controls.ingest(environment, data)
        document = accepted.document
        job = dict(document_id=str(document.document_id))
    selected = NativePipeline(journal, files)
    lock, marker = selected.lock_path, tmp_path / "helper.json"
    job.update(
        kind=kind,
        root=str(tmp_path),
        profile=settings.model_dump(mode="json"),
        helper=helper_script(lock, marker),
    )
    parent, child = spawn(job, tmp_path), None
    try:
        identity = marker_when_ready(marker, parent)
        child = identity["pid"]
        assert identity["parent"] == parent.pid and identity["group"] == child
        before = journal.history(document.document_id)
        assert len(before) == 1 and before[0].state == "running"
        inode = lock.stat().st_ino
        parent.kill()
        parent.wait(timeout=3.0)
        assert identity["inherited"], "a live helper must inherit its supervisor's processing lock"
        with pytest.raises(PipelineError, match="^processing_busy$"):
            selected.process(document.document_id, native_controls.selected())
        assert journal.history(document.document_id) == before
        assert journal.get_candidate(before[0].attempt_id) is None
        os.killpg(child, signal.SIGKILL)
        child = None
        owner = acquire_after_exit(lock)
        try:
            selected._interrupt_prior()  # Explicit owner recovery, without stage execution/replay.
            assert lock.stat().st_ino == inode == identity["inode"]
        finally:
            owner.__exit__(None, None, None)
        history = journal.history(document.document_id)
        assert len(history) == 1 and history[0].state == "interrupted"
        assert history[0].attempt_id == before[0].attempt_id
        assert history[0].reason.code == "attempt_interrupted"
        assert journal.get_candidate(before[0].attempt_id) is None
        record = dict(
            kind=kind,
            worker_pid=identity["pid"],
            lock_inode=inode,
            busy_preserved_history=True,
            outcome="interrupted_after_exclusive_ownership",
            attempt_id=str(history[0].attempt_id),
            automatic_replay=False,
            execution_kind="owned_fault_helper_not_real_provider",
        )
        receipt = tmp_path / "ownership-receipt.json"
        receipt.write_text(json.dumps(record, sort_keys=True))
        print(json.dumps(dict(record, receipt=str(receipt)), sort_keys=True))
    finally:
        if parent.poll() is None:
            parent.kill()
        parent.wait(timeout=3.0)
        if parent.stderr:
            parent.stderr.close()
        if child is not None:
            try:
                os.killpg(child, signal.SIGKILL)
            except ProcessLookupError:
                pass


@pytest.mark.parametrize(
    "case", ["bool", "negative", "stdin", "closed", "directory", "pipe", "hardlink", "competing"]
)
def test_invalid_model_lock_cannot_spawn(tmp_path, monkeypatch, case):
    opened = []
    with OwnershipLock(tmp_path / "lock") as owner:
        if case == "bool":
            fd = True
        elif case == "negative":
            fd = -1
        elif case == "stdin":
            fd = 0
        elif case == "closed":
            fd = os.dup(owner.descriptor)
            os.close(fd)
        elif case == "directory":
            fd = os.open(tmp_path, os.O_RDONLY)
            opened.append(fd)
        elif case == "pipe":
            read, write = os.pipe()
            opened.extend((read, write))
            fd = read
        elif case == "hardlink":
            (tmp_path / "alias").hardlink_to(tmp_path / "lock")
            fd = owner.descriptor
        else:
            fd = os.open(tmp_path / "lock", os.O_RDWR)
            opened.append(fd)
        monkeypatch.setattr(
            ollama.subprocess, "Popen", lambda *a, **k: pytest.fail("invalid lock spawned helper")
        )
        settings = model_controls.load_profile(ROOT / "configs/extract-model.toml")
        request = ollama.HelperRequest(
            operation="inspect",
            profile=settings,
            unit=None,
            expected_identity=None,
            repair_base64=None,
            repair_kind=None,
            deadline=time.monotonic() + 2.0,
        )
        try:
            with pytest.raises(ollama.ModelError, match="^model_invalid_lock$"):
                ollama.ModelProbe().invoke(request, lock_fd=fd)
        finally:
            for descriptor in opened:
                os.close(descriptor)


def test_all_model_initial_and_repair_calls_receive_same_owner(model_context, monkeypatch):
    c = model_context
    c["provider"].fault, c["provider"].at = "syntax", 1
    original, descriptors = c["provider"].run_unit, []

    def check(profile, unit, **kwargs):
        descriptor = kwargs["lock_fd"]
        assert os.fstat(descriptor).st_ino == c["stage"].lock_path.stat().st_ino
        with pytest.raises(WorkerError, match="processing_busy"):
            with OwnershipLock(c["stage"].lock_path):
                pass
        descriptors.append(descriptor)
        return original(profile, unit, **kwargs)

    monkeypatch.setattr(c["provider"], "run_unit", check)
    result = model_controls.run(c)
    assert result.attempt.state == "succeeded", result.attempt.reason
    assert len(descriptors) == 4 and len(set(descriptors)) == 1
    with pytest.raises(OSError):
        os.fstat(descriptors[0])  # stage closes its own descriptor after all calls


def test_inherited_model_owner_is_host_only_and_never_unlocked_by_helper(tmp_path):
    lock = tmp_path / "model.lock"
    with OwnershipLock(lock) as owner:
        inode = lock.stat().st_ino
        fd = owner.descriptor
        script = (
            "import fcntl,json,os,sys;request=json.loads(sys.stdin.readline());"
            f"fcntl.flock({fd},fcntl.LOCK_EX|fcntl.LOCK_NB);"
            f"result=dict(inode=os.fstat({fd}).st_ino,request_contains_fd='lock_fd' in request);"
            "print(json.dumps(dict(kind='result',result=result)),flush=True)"
        )
        profile = model_controls.load_profile(ROOT / "configs/extract-model.toml")
        request = ollama.HelperRequest(
            operation="inspect",
            profile=profile,
            unit=None,
            expected_identity=None,
            repair_base64=None,
            repair_kind=None,
            deadline=time.monotonic() + 3.0,
        )
        result = ollama.ModelProbe(command=(sys.executable, "-c", script)).invoke(
            request, lock_fd=fd
        )
        assert result["result"] == dict(inode=inode, request_contains_fd=False)
        assert result["receipt"]["reaped"] and result["receipt"]["returncode"] == 0
        assert os.fstat(fd).st_ino == inode
        with pytest.raises(WorkerError, match="processing_busy"):
            with OwnershipLock(lock):
                pass
    with OwnershipLock(lock):
        assert lock.stat().st_ino == inode


@pytest.mark.parametrize(
    "phase,code",
    [("before_rename", 71), ("after_rename", 72), ("before_commit", 73), ("after_commit", 74)],
)
def test_publication_crash_and_explicit_retry_preserve_exact_history(
    native_environment, phase, code
):
    journal, files, root = native_environment
    accepted = native_controls.ingest(native_environment)
    settings = native_controls.selected()
    marker = root / "crash.json"
    job = dict(
        kind=phase,
        root=str(root),
        marker=str(marker),
        profile=settings.model_dump(mode="json"),
        document_id=str(accepted.document.document_id),
    )
    parent = spawn(job, root)
    try:
        _, errors = parent.communicate(timeout=25.0)
        assert parent.returncode == code, errors.decode()[-1000:]
    finally:
        if parent.poll() is None:
            parent.kill()
            parent.wait(timeout=3.0)
    record = json.loads(marker.read_text())
    attempt = journal.get_attempt(UUID(record["attempt_id"]))
    assert attempt is not None
    candidate_record = journal.get_candidate(attempt.attempt_id)
    candidate_path = (
        files.root
        / ("pending" if phase == "before_rename" else "objects")
        / record["directory"]
        / "data"
    )
    orphan_bytes = candidate_path.read_bytes()
    proposed = CandidateExtraction.model_validate_json(orphan_bytes)
    assert proposed.attempt_id == attempt.attempt_id and proposed.proposal_only
    if phase == "after_commit":
        assert attempt.state == "succeeded" and candidate_record is not None
        assert candidate_record.candidate_id == proposed.extraction_id
    else:
        assert attempt.state == "running" and candidate_record is None
        artifact_id = UUID(record["directory"])
        assert journal.get_artifact(artifact_id) is None
        with pytest.raises(ArtifactError, match="artifact_not_found"):
            files.read_bytes(artifact_id, lookup=journal.get_artifact, max_bytes=20_000_000)
    original = files.read_bytes(
        accepted.source.artifact_id, lookup=journal.get_artifact, max_bytes=20_000_000
    )
    assert hashlib.sha256(original).hexdigest() == accepted.source.content_sha256
    selected = NativePipeline(journal, files)
    inode = selected.lock_path.stat().st_ino
    retry = selected.process(
        accepted.document.document_id, settings, retry_of_attempt_id=attempt.attempt_id
    )
    assert retry.attempt.state == "succeeded" and retry.candidate is not None
    assert retry.attempt.attempt_id != attempt.attempt_id
    assert retry.attempt.retry_of_attempt_id == attempt.attempt_id
    history = journal.history(accepted.document.document_id)
    assert len(history) == 2 and history[1] == retry.attempt
    assert history[0].state == ("succeeded" if phase == "after_commit" else "interrupted")
    if phase == "after_commit":
        assert (
            history[0] == attempt and journal.get_candidate(attempt.attempt_id) == candidate_record
        )
    assert candidate_path.read_bytes() == orphan_bytes and selected.lock_path.stat().st_ino == inode
    assert (
        files.read_bytes(
            accepted.source.artifact_id, lookup=journal.get_artifact, max_bytes=20_000_000
        )
        == original
    )
    with journal.engine.connect() as connection:
        assert not connection.exec_driver_sql("PRAGMA foreign_key_check").all()
        assert connection.exec_driver_sql("PRAGMA integrity_check").scalar_one() == "ok"
    print(
        json.dumps(
            dict(
                phase=phase,
                first_state=history[0].state,
                retry_state=retry.attempt.state,
                first_attempt_id=str(attempt.attempt_id),
                retry_attempt_id=str(retry.attempt.attempt_id),
                original_sha256=accepted.source.content_sha256,
                automatic_replay=False,
            ),
            sort_keys=True,
        )
    )


def test_busy_acquisition_never_interrupts_unfinished_attempt(model_context):
    c = model_context
    before = c["journal"].get_attempt(c["attempt"].attempt_id)
    with OwnershipLock(c["stage"].lock_path):
        with pytest.raises(PipelineError, match="processing_busy"):
            NativePipeline(c["journal"], c["files"]).process(
                c["document"].document_id, native_controls.selected()
            )
    assert c["journal"].get_attempt(c["attempt"].attempt_id) == before
    with c["journal"].engine.connect() as connection:
        assert connection.execute(text("SELECT count(*) FROM attempts")).scalar_one() == 1
