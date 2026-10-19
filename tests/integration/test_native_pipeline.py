"""Owned-process/native integration in disposable storage; no real OCR or corpus labels."""

import base64
import io
import os
import signal
import subprocess
import sys
import time
from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from reportlab.pdfgen import canvas
from sqlalchemy import text

from extraction_workbench.artifacts import ArtifactStore
from extraction_workbench.config import load_profile
from extraction_workbench.contracts import CandidateExtraction, PageObservation
from extraction_workbench.ingestion import Ingester
from extraction_workbench.pipeline import NativePipeline, PipelineError
from extraction_workbench.storage import Journal, JournalError, journal_engine
from extraction_workbench.worker import (
    NativeReply,
    NativeRequest,
    OwnedWorker,
    OwnershipLock,
    RulesReply,
    WorkerError,
)

ROOT = Path(__file__).resolve().parents[2]


def selected(**limits):
    profile = load_profile(ROOT / "configs/extract-rules.toml")
    return profile.model_copy(update={"limits": profile.limits.model_copy(update=limits)})


def pdf(*, pages=1, blank_second=False):
    stream = io.BytesIO()
    doc = canvas.Canvas(stream, pagesize=(600, 800), invariant=1)
    for number in range(pages):
        if not (number == 1 and blank_second):
            doc.setFont("Helvetica", 10)
            for text_value, x, y in [
                ("Invoice INV-100", 40, 760),
                ("Vendor: ACME Tools", 40, 735),
                ("Date: 2026-10-19", 40, 710),
                ("Currency: USD", 40, 685),
                ("Description", 40, 650),
                ("Qty", 300, 650),
                ("Unit Price", 380, 650),
                ("Amount", 480, 650),
                ("Steel bolt", 40, 620),
                ("2", 310, 620),
                ("10.00", 400, 620),
                ("20.00", 500, 620),
                ("Steel bolt", 40, 595),
                ("2", 310, 595),
                ("10.00", 400, 595),
                ("20.00", 500, 595),
                ("Subtotal: 40.00", 40, 560),
                ("Tax: 0.00", 40, 535),
                ("Total: 999.00", 40, 510),
            ]:
                doc.drawString(x, y, text_value)
        doc.showPage()
    doc.save()
    return stream.getvalue()


@pytest.fixture
def environment(tmp_path):
    engine = journal_engine(tmp_path / "journal.sqlite")
    config = Config(str(ROOT / "alembic.ini"))
    with engine.begin() as connection:
        config.attributes["connection"] = connection
        command.upgrade(config, "head")
    journal = Journal(engine)
    with ArtifactStore(tmp_path / "files", create=True) as files:
        yield journal, files, tmp_path
    engine.dispose()


def ingest(environment, data=None, profile=None):
    journal, files, _ = environment
    return Ingester(files, journal, (profile or selected()).limits).ingest(
        (data or pdf(),), original_filename="native-test.pdf"
    )


def stored_pages(journal, attempt_id):
    with journal.engine.connect() as connection:
        return tuple(
            PageObservation.model_validate_json(row)
            for row in connection.execute(
                text(
                    "SELECT record FROM page_observations WHERE attempt_id=:id ORDER BY page_number"
                ),
                {"id": str(attempt_id)},
            ).scalars()
        )


class ScriptWorker(OwnedWorker):
    """Trusted harness substitution; never a document/provider-selected command."""

    def __init__(self, script):
        self.script = script

    def _command(self, arguments):
        return (sys.executable, "-c", self.script, *arguments)


def native_request(receipt, profile=None):
    return NativeRequest(
        operation="native",
        source=receipt.source,
        profile=profile or selected(),
        attempt_id=uuid4(),
        observation_id=uuid4(),
        page_number=1,
        data_base64=base64.b64encode(pdf()).decode("ascii"),
    )


def test_real_native_pipeline_commits_verified_candidate_and_preserves_original(environment):
    journal, files, root = environment
    original = pdf()
    receipt = ingest(environment, original)
    result = NativePipeline(journal, files).process(receipt.document.document_id, selected())
    assert result.attempt.state == "succeeded" and result.candidate is not None
    assert journal.get_attempt(result.attempt.attempt_id) == result.attempt
    record = journal.get_candidate(result.attempt.attempt_id)
    assert record is not None
    candidate_data = files.read_bytes(
        record.candidate_artifact_id, lookup=journal.get_artifact, max_bytes=20_000_000
    )
    assert CandidateExtraction.model_validate_json(candidate_data) == result.candidate
    assert result.candidate.printed_total.value == "999.00"
    assert result.candidate.printed_tax.value == "0.00"
    assert len(result.candidate.line_items) == 2 and result.candidate.proposal_only
    assert len({r.row_id for r in result.candidate.line_items}) == 2
    assert (
        files.read_bytes(
            receipt.source.artifact_id, lookup=journal.get_artifact, max_bytes=20_000_000
        )
        == original
    )
    assert [p.state for p in stored_pages(journal, result.attempt.attempt_id)] == ["observed"]
    assert all(r.reaped and r.returncode == 0 for r in result.workers)
    assert len(result.workers) == 2  # one native worker and one rules worker
    assert {e.stage for e in journal.events(result.attempt.attempt_id)} >= {
        "attempt",
        "observation",
        "mapping",
        "candidate",
    }
    versions = {v.component for v in result.attempt.version_manifest.identities}
    assert versions >= {"code", "lock", "configuration", "schema", "normalizer", "provider"}
    (root / "pipeline-result.json").write_text(result.model_dump_json(indent=2))


def test_failed_second_page_keeps_first_diagnostics_and_no_complete_candidate(environment):
    journal, files, _ = environment
    receipt = ingest(environment, pdf(pages=2, blank_second=True))
    result = NativePipeline(journal, files).process(receipt.document.document_id, selected())
    assert result.attempt.state == "failed" and result.candidate is None
    assert journal.get_candidate(result.attempt.attempt_id) is None
    assert [p.state for p in stored_pages(journal, result.attempt.attempt_id)] == [
        "observed",
        "failed",
    ]
    assert result.attempt.reason.page_number == 2
    assert result.attempt.reason.code == "no_usable_text"
    assert result.observations[0].source_artifact_ids


def test_busy_owner_has_no_competing_attempt_and_inode_is_not_replaced(environment):
    journal, files, _ = environment
    receipt = ingest(environment)
    pipeline = NativePipeline(journal, files)
    with OwnershipLock(pipeline.lock_path):
        inode = pipeline.lock_path.stat().st_ino
        with pytest.raises(PipelineError, match="^processing_busy$"):
            pipeline.process(receipt.document.document_id, selected())
        assert journal.history(receipt.document.document_id) == ()
        assert pipeline.lock_path.stat().st_ino == inode
    result = pipeline.process(receipt.document.document_id, selected())
    assert result.attempt.state == "succeeded" and pipeline.lock_path.stat().st_ino == inode


def test_worker_timeout_terminates_and_reaps_actual_child(environment):
    _, _, root = environment
    receipt = ingest(environment)
    worker = ScriptWorker("import time; time.sleep(30)")
    with OwnershipLock(root / "owned.lock") as owner:
        with pytest.raises(WorkerError) as error:
            worker.run(
                native_request(receipt),
                lock_fd=owner.descriptor,
                deadline=time.monotonic() + 0.3,
                limit_name="page_deadline_seconds",
                configured_limit=0.3,
                max_input_bytes=1_000_000,
                max_output_bytes=1_000_000,
            )
    assert str(error.value) == "stage_timeout"
    assert error.value.receipt.reaped and error.value.receipt.terminated
    assert error.value.receipt.returncode is not None
    with pytest.raises(ProcessLookupError):
        os.kill(error.value.receipt.pid, 0)


def test_whole_attempt_deadline_is_not_reset_for_each_stage(environment):
    journal, files, _ = environment
    receipt = ingest(environment)
    profile = selected(
        page_deadline_seconds=0.3,
        attempt_deadline_seconds=0.3,
        model_call_seconds=0.3,
        connect_seconds=0.1,
        write_seconds=0.1,
        pool_seconds=0.1,
    )
    worker = ScriptWorker("import time; time.sleep(30)")
    result = NativePipeline(journal, files, worker=worker).process(
        receipt.document.document_id, profile
    )
    assert result.attempt.state == "failed" and result.attempt.reason.code == "stage_timeout"
    assert result.attempt.reason.limit_name == "attempt_deadline_seconds"
    assert result.attempt.reason.observed_value >= result.attempt.reason.configured_limit
    assert result.workers[-1].terminated and result.workers[-1].reaped
    assert journal.get_candidate(result.attempt.attempt_id) is None


@pytest.mark.parametrize(
    "script,code",
    [
        ("import os,sys; os.write(int(sys.argv[3]),b'not json')", "invalid_worker_response"),
        ("import sys; sys.exit(7)", "worker_failed"),
        ("import os,sys; os.write(int(sys.argv[3]),b'x'*20000)", "response_limit_exceeded"),
    ],
)
def test_invalid_crashed_or_oversized_worker_has_bounded_safe_failure(environment, script, code):
    _, _, root = environment
    receipt = ingest(environment)
    with OwnershipLock(root / "protocol.lock") as owner:
        with pytest.raises(WorkerError, match=f"^{code}$") as error:
            ScriptWorker(script).run(
                native_request(receipt),
                lock_fd=owner.descriptor,
                deadline=time.monotonic() + 3,
                limit_name="page_deadline_seconds",
                configured_limit=3.0,
                max_input_bytes=1_000_000,
                max_output_bytes=1000,
            )
    assert error.value.receipt.reaped


def test_publication_fault_rolls_back_success_but_retains_completed_orphan_file(environment):
    journal, files, _ = environment
    receipt = ingest(environment)
    with journal.engine.begin() as connection:
        connection.exec_driver_sql(
            "CREATE TRIGGER fail_candidate BEFORE INSERT ON candidates "
            "BEGIN SELECT RAISE(ABORT,'controlled publication failure'); END"
        )
    result = NativePipeline(journal, files).process(receipt.document.document_id, selected())
    assert result.attempt.state == "failed" and result.candidate is None
    assert journal.get_candidate(result.attempt.attempt_id) is None
    orphan = next(a for a in result.artifacts if a.kind == "candidate")
    assert journal.get_artifact(orphan.artifact_id) is None
    data = files.read_bytes(
        orphan.artifact_id, lookup=lambda identity: orphan, max_bytes=20_000_000
    )
    assert CandidateExtraction.model_validate_json(data).attempt_id == result.attempt.attempt_id


def test_manual_retry_keeps_earlier_attempt_and_fresh_identity(environment):
    journal, files, _ = environment
    receipt = ingest(environment)
    pipeline = NativePipeline(journal, files)
    first = pipeline.process(receipt.document.document_id, selected())
    second = pipeline.process(
        receipt.document.document_id, selected(), retry_of_attempt_id=first.attempt.attempt_id
    )
    assert second.attempt.state == "succeeded"
    assert second.attempt.retry_of_attempt_id == first.attempt.attempt_id
    assert second.attempt.attempt_id != first.attempt.attempt_id
    assert journal.get_attempt(first.attempt.attempt_id) == first.attempt


def test_stale_attempt_is_interrupted_only_after_ownership_without_stage_replay(environment):
    journal, files, _ = environment
    receipt = ingest(environment)
    pipeline = NativePipeline(journal, files)
    completed = pipeline.process(receipt.document.document_id, selected())
    stale = completed.attempt.model_copy(
        update={
            "attempt_id": uuid4(),
            "state": "created",
            "started_at": None,
            "finished_at": None,
            "reason": None,
        }
    )
    journal.create_attempt(stale)
    with OwnershipLock(pipeline.lock_path):
        with pytest.raises(PipelineError, match="processing_busy"):
            pipeline.process(receipt.document.document_id, selected())
        assert journal.get_attempt(stale.attempt_id).state == "created"
    result = pipeline.process(receipt.document.document_id, selected())
    assert journal.get_attempt(stale.attempt_id).state == "interrupted"
    assert journal.get_candidate(stale.attempt_id) is None
    assert result.attempt.state == "succeeded"


def test_symlink_lock_cannot_select_another_inode(tmp_path):
    target = tmp_path / "target"
    target.write_text("retained")
    link = tmp_path / "lock"
    link.symlink_to(target)
    with pytest.raises(WorkerError, match="invalid_lock"):
        with OwnershipLock(link):
            pass
    assert target.read_text() == "retained"


@pytest.mark.parametrize("abrupt", [False, True])
def test_surviving_worker_retains_lock_after_supervisor_exit(tmp_path, abrupt):
    lock = tmp_path / "inherited.lock"
    marker = tmp_path / "worker.json"
    worker_script = (
        "import json,os,sys,time; "
        "open(sys.argv[1],'w').write(json.dumps({'pid':os.getpid()})); time.sleep(15)"
    )
    supervisor_script = (
        "import subprocess,sys,os; from pathlib import Path; "
        "from extraction_workbench.worker import OwnershipLock; "
        "owner=OwnershipLock(Path(sys.argv[1])); owner.__enter__(); "
        "child=subprocess.Popen([sys.executable,'-c',sys.argv[3],sys.argv[2]],"
        "pass_fds=(owner.descriptor,),start_new_session=True,stdout=subprocess.DEVNULL,"
        "stderr=subprocess.DEVNULL); print(child.pid,flush=True); "
        + ("os._exit(0)" if abrupt else "owner.__exit__(None,None,None)")
    )
    parent = subprocess.Popen(
        [sys.executable, "-c", supervisor_script, str(lock), str(marker), worker_script],
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
    )
    pid = None
    try:
        output, _ = parent.communicate(timeout=5)
        pid = int(output)
        deadline = time.monotonic() + 5
        while not marker.exists() and time.monotonic() < deadline:
            time.sleep(0.02)
        assert marker.exists() and parent.returncode == 0
        assert pid > 0
        inode = lock.stat().st_ino
        with pytest.raises(WorkerError, match="processing_busy"):
            with OwnershipLock(lock):
                pass
        os.killpg(pid, signal.SIGKILL)
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            try:
                with OwnershipLock(lock):
                    break
            except WorkerError:
                time.sleep(0.02)
        else:
            pytest.fail("owned orphan did not release inherited lock")
        assert lock.stat().st_ino == inode
    finally:
        if parent.poll() is None:
            parent.kill()
            parent.wait(timeout=5)
        if pid is not None:
            try:
                os.killpg(pid, signal.SIGKILL)
            except ProcessLookupError:
                pass


def test_page_deadline_remains_distinct_from_the_whole_attempt_bound(environment):
    journal, files, _ = environment
    receipt = ingest(environment)
    result = NativePipeline(
        journal, files, worker=ScriptWorker("import time; time.sleep(30)")
    ).process(receipt.document.document_id, selected(page_deadline_seconds=0.2))
    assert result.attempt.state == "failed" and result.attempt.reason.code == "stage_timeout"
    assert result.attempt.reason.limit_name == "page_deadline_seconds"
    assert result.workers[-1].terminated and result.workers[-1].reaped


@pytest.mark.parametrize("fault", ["native_scope", "mapping_coverage"])
def test_parent_rejects_wrong_child_scope_or_incomplete_returned_coverage(environment, fault):
    class TamperWorker(OwnedWorker):
        def run(self, request, **kwargs):
            reply, receipt = super().run(request, **kwargs)
            if fault == "native_scope" and isinstance(reply, NativeReply):
                reply = reply.model_copy(
                    update={
                        "observation": reply.observation.model_copy(update={"attempt_id": uuid4()})
                    }
                )
            elif fault == "mapping_coverage" and isinstance(reply, RulesReply):
                reply = reply.model_copy(
                    update={
                        "result": reply.result.model_copy(
                            update={"coverage": reply.result.coverage[:-1]}
                        )
                    }
                )
            return reply, receipt

    journal, files, _ = environment
    receipt = ingest(environment)
    result = NativePipeline(journal, files, worker=TamperWorker()).process(
        receipt.document.document_id, selected()
    )
    assert result.attempt.state == "failed" and result.candidate is None
    assert result.attempt.reason.code == "invalid_worker_response"
    assert journal.get_candidate(result.attempt.attempt_id) is None


def test_corrupt_original_fails_verification_without_launching_native_code(environment):
    journal, files, _ = environment
    receipt = ingest(environment)
    metadata = journal.get_artifact(receipt.source.artifact_id)
    path = files.root / metadata.internal_locator
    original = path.read_bytes()
    path.chmod(0o600)  # explicitly defeat protection only for this owned fault-injection file
    path.write_bytes(b"X" + original[1:])  # fault only in this disposable test's original
    path.chmod(0o400)
    result = NativePipeline(journal, files).process(receipt.document.document_id, selected())
    assert result.attempt.state == "failed" and result.candidate is None and result.workers == ()
    assert result.attempt.reason.code == "artifact_hash_mismatch"


def test_tighter_profile_page_bound_is_explicit_and_does_not_truncate(environment):
    journal, files, _ = environment
    receipt = ingest(environment, pdf(pages=2))
    result = NativePipeline(journal, files).process(
        receipt.document.document_id, selected(max_pages=1)
    )
    assert result.attempt.state == "failed" and result.workers == ()
    assert result.attempt.reason.code == "page_limit_exceeded"
    assert (result.attempt.reason.configured_limit, result.attempt.reason.observed_value) == (1, 2)


def test_uncertain_response_after_commit_preserves_success_for_inspection(environment):
    class LostResponseJournal(Journal):
        def publish(self, *args, **kwargs):
            super().publish(*args, **kwargs)
            raise JournalError("journal_write_failed")

    journal, files, _ = environment
    receipt = ingest(environment)
    with pytest.raises(PipelineError, match="publication_outcome_unknown") as error:
        NativePipeline(LostResponseJournal(journal.engine), files).process(
            receipt.document.document_id, selected()
        )
    saved = journal.get_attempt(error.value.attempt_id)
    assert saved.state == "succeeded" and saved.reason is None
    assert journal.get_candidate(saved.attempt_id) is not None
    assert len(journal.history(receipt.document.document_id)) == 1


def test_trace_startup_failure_returns_known_attempt_for_later_interruption(environment):
    class NoTraceJournal(Journal):
        def events(self, attempt_id):
            raise JournalError("journal_read_failed")

    journal, files, _ = environment
    receipt = ingest(environment)
    with pytest.raises(PipelineError, match="publication_outcome_unknown") as error:
        NativePipeline(NoTraceJournal(journal.engine), files).process(
            receipt.document.document_id, selected()
        )
    saved = journal.get_attempt(error.value.attempt_id)
    assert saved.state == "running" and journal.get_candidate(saved.attempt_id) is None
    result = NativePipeline(journal, files).process(receipt.document.document_id, selected())
    assert journal.get_attempt(saved.attempt_id).state == "interrupted"
    assert result.attempt.state == "succeeded"
