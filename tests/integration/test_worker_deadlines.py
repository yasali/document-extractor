"""T030: owned finite process drills and synthetic clocks; no real OCR/model or corpus."""

import json
import os
import signal
import subprocess
import sys
import time
from threading import Event, Thread
from types import SimpleNamespace

import pytest
import test_model_mapping as model_controls
import test_native_pipeline as native_controls
import test_page_routing as routing_controls
from sqlalchemy import event

from extraction_workbench import pipeline, worker
from extraction_workbench.adapters import ocr
from extraction_workbench.worker import OwnedWorker, OwnershipLock, WorkerError

native_environment = native_controls.environment
model_context = model_controls.context


class Clock:
    def __init__(self):
        self.start = time.monotonic()
        self.elapsed = 0.0

    def monotonic(self):
        return self.start + self.elapsed


def invoke(environment, selected_worker, *, allowance=2.0, cancelled=None):
    accepted = native_controls.ingest(environment)
    with OwnershipLock(environment[2] / "drill.lock") as lock:
        return selected_worker.run(
            native_controls.native_request(accepted),
            lock_fd=lock.descriptor,
            deadline=time.monotonic() + allowance,
            limit_name="page_deadline_seconds",
            configured_limit=abs(allowance),
            max_input_bytes=1_000_000,
            max_output_bytes=1_000_000,
            cancelled=cancelled,
        )


@pytest.mark.parametrize("cancelled", [False, True])
def test_preflight_stop_never_launches_owned_work(native_environment, cancelled):
    class NeverSpawn(OwnedWorker):
        def _command(self, arguments):
            pytest.fail("preflight stop must not construct or launch a command")

    stop = Event()
    if cancelled:
        stop.set()
    with pytest.raises(WorkerError) as failure:
        invoke(
            native_environment, NeverSpawn(), allowance=2.0 if cancelled else -1.0, cancelled=stop
        )
    assert str(failure.value) == ("attempt_interrupted" if cancelled else "stage_timeout")
    assert failure.value.receipt is None


@pytest.mark.parametrize("resist", [False, True])
def test_hung_native_leader_is_bounded_and_reaped(native_environment, resist):
    script = "import signal,time; "
    if resist:
        script += "signal.signal(signal.SIGTERM, signal.SIG_IGN); "
    script += "time.sleep(10)"
    started = time.monotonic()
    with pytest.raises(WorkerError, match="^stage_timeout$") as failure:
        invoke(native_environment, native_controls.ScriptWorker(script), allowance=0.4)
    error = failure.value
    assert error.receipt.reaped and error.receipt.terminated
    assert error.receipt.returncode is not None
    assert error.limit_name == "page_deadline_seconds" and error.configured_limit == 0.4
    assert error.observed_value >= 0.4
    assert time.monotonic() - started < 3.0


def wait_absent(pid):
    deadline = time.monotonic() + 3.0
    while time.monotonic() < deadline:
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return
        time.sleep(0.02)
    pytest.fail(f"owned descendant {pid} still exists after cleanup")


@pytest.mark.parametrize("leader_exit,cancel", [(True, False), (False, False), (False, True)])
def test_owned_descendant_cannot_survive_leader_or_cancellation(
    native_environment, leader_exit, cancel
):
    root = native_environment[2]
    marker = root / "descendant.json"
    child = (
        "import os,signal,time,json; "
        "signal.signal(signal.SIGTERM,signal.SIG_IGN); "
        f"open({str(marker)!r},'w').write(json.dumps(dict(pid=os.getpid(),pgid=os.getpgrp()))); "
        "time.sleep(10)"
    )
    script = (
        "import os,subprocess,sys,time; "
        f"child=subprocess.Popen([sys.executable,'-c',{child!r}],pass_fds=(int(sys.argv[1]),)); "
        f"marker={str(marker)!r}\n"
        "end=time.monotonic()+2\n"
        "while not os.path.exists(marker) and time.monotonic()<end: time.sleep(.01)\n"
        + ("sys.exit(7)" if leader_exit else "time.sleep(10)")
    )
    stop = Event()

    def cancel_when_ready():
        deadline = time.monotonic() + 2.0
        while not marker.exists() and time.monotonic() < deadline:
            time.sleep(0.01)
        stop.set()

    thread = Thread(target=cancel_when_ready) if cancel else None
    sentinel = subprocess.Popen(
        [sys.executable, "-c", "import time;time.sleep(10)"], start_new_session=True
    )
    try:
        if thread:
            thread.start()
        started = time.monotonic()
        with pytest.raises(WorkerError) as failure:
            invoke(
                native_environment,
                native_controls.ScriptWorker(script),
                allowance=0.8,
                cancelled=stop,
            )
        assert marker.exists(), "child startup must be observed before judging cleanup"
        child_identity = json.loads(marker.read_text())
        assert failure.value.receipt.reaped
        assert child_identity["pgid"] == failure.value.receipt.pid
        assert str(failure.value) == (
            "worker_failed" if leader_exit else "attempt_interrupted" if cancel else "stage_timeout"
        )
        wait_absent(child_identity["pid"])
        assert time.monotonic() - started < 4.0
        assert sentinel.poll() is None, "independent process must not be targeted"
    finally:
        if thread:
            thread.join(timeout=3.0)
        if marker.exists():
            identity = json.loads(marker.read_text())
            try:
                os.killpg(identity["pgid"], signal.SIGKILL)
            except ProcessLookupError:
                pass
        sentinel.terminate()
        sentinel.wait(timeout=3.0)
    with OwnershipLock(root / "drill.lock"):
        pass  # descendants must also release their inherited lock descriptor


def test_cleanup_permission_failure_is_typed_and_never_claims_reaping(
    native_environment, monkeypatch
):
    processes = []
    real_spawn, real_signal = subprocess.Popen, os.killpg

    def spawn(*args, **kwargs):
        process = real_spawn(*args, **kwargs)
        processes.append(process)
        return process

    def denied(pgid, sig):
        if sig:
            raise PermissionError("controlled owned-group signal failure")
        return real_signal(pgid, sig)

    monkeypatch.setattr(
        worker,
        "subprocess",
        SimpleNamespace(
            Popen=spawn, DEVNULL=subprocess.DEVNULL, TimeoutExpired=subprocess.TimeoutExpired
        ),
    )
    monkeypatch.setattr(os, "killpg", denied)
    try:
        with pytest.raises(WorkerError, match="^worker_cleanup_failed$") as failure:
            invoke(
                native_environment,
                native_controls.ScriptWorker("import time;time.sleep(10)"),
                allowance=0.1,
            )
        assert not failure.value.receipt.reaped
        assert failure.value.limit_name is None
    finally:
        monkeypatch.setattr(os, "killpg", real_signal)
        for process in processes:
            if process.poll() is None:
                real_signal(process.pid, signal.SIGKILL)
            process.wait(timeout=3.0)


def test_attempt_budget_decreases_across_required_native_pages(native_environment, monkeypatch):
    clock = Clock()
    monkeypatch.setattr(pipeline, "time", clock)
    deadlines = []

    class AdvancingWorker(OwnedWorker):
        def run(self, request, **kwargs):
            deadlines.append((kwargs["deadline"], kwargs["limit_name"]))
            result = super().run(request, **kwargs)
            clock.elapsed += 6.0
            return result

    journal, files, _ = native_environment
    settings = native_controls.selected(
        page_deadline_seconds=6.0,
        attempt_deadline_seconds=10.0,
        model_call_seconds=2.0,
        connect_seconds=0.1,
        write_seconds=0.1,
        pool_seconds=0.1,
    )
    accepted = native_controls.ingest(native_environment, native_controls.pdf(pages=3))
    result = pipeline.NativePipeline(journal, files, worker=AdvancingWorker()).process(
        accepted.document.document_id, settings
    )
    assert deadlines == [
        (clock.start + 6.0, "page_deadline_seconds"),
        (clock.start + 10.0, "attempt_deadline_seconds"),
    ]
    assert result.attempt.reason.code == "stage_timeout"
    assert result.attempt.reason.limit_name == "attempt_deadline_seconds"
    assert result.attempt.reason.configured_limit == 10.0
    assert result.attempt.reason.observed_value >= 10.0
    assert len(result.observations) == 3 and result.observations[-1].state == "pending"
    assert result.candidate is None and journal.get_candidate(result.attempt.attempt_id) is None


@pytest.mark.parametrize("routed", [False, True])
def test_cleanup_failure_remains_visible_after_attempt_expiry(
    native_environment, monkeypatch, routed
):
    clock = Clock()
    monkeypatch.setattr(pipeline, "time", clock)

    class FailedCleanup(OwnedWorker):
        def run(self, request, **kwargs):
            clock.elapsed += 1000.0
            raise WorkerError(
                "worker_cleanup_failed",
                receipt=worker.WorkerReceipt(
                    pid=123,
                    returncode=None,
                    elapsed_seconds=1.2,
                    output_bytes=0,
                    terminated=True,
                    reaped=False,
                ),
            )

    journal, files, _ = native_environment
    accepted = native_controls.ingest(native_environment)
    selected_pipeline = pipeline.RoutedPipeline if routed else pipeline.NativePipeline
    result = selected_pipeline(journal, files, worker=FailedCleanup()).process(
        accepted.document.document_id, native_controls.selected()
    )
    assert result.attempt.reason.code == "worker_cleanup_failed"
    assert result.attempt.reason.limit_name is None
    assert not result.workers[-1].reaped
    assert result.attempt.state == "failed" and result.candidate is None
    assert journal.get_candidate(result.attempt.attempt_id) is None


@pytest.mark.parametrize("repair", [False, True])
def test_remaining_attempt_caps_every_model_call_and_repair(model_context, monkeypatch, repair):
    c = model_context
    clock, allowances = Clock(), []
    monkeypatch.setattr(pipeline, "time", clock)
    original = c["provider"].run_unit
    if repair:
        c["provider"].fault, c["provider"].at = "syntax", 1

    def advance(profile, unit, **kwargs):
        allowances.append((kwargs["deadline"], kwargs["deadline"] - clock.monotonic()))
        result = original(profile, unit, **kwargs)
        clock.elapsed += 3.0
        return result

    monkeypatch.setattr(c["provider"], "run_unit", advance)
    result = c["stage"].run(
        c["source"],
        c["document"],
        c["attempt"],
        c["observations"],
        c["declarations"],
        c["profile"],
        deadline=clock.start + 8.0,
    )
    assert [x[0] for x in allowances] == [clock.start + 8.0] * 3
    assert [x[1] for x in allowances] == [8.0, 5.0, 2.0]
    assert result.attempt.reason.code == "stage_timeout"
    assert result.attempt.reason.limit_name == "attempt_deadline_seconds"
    assert (
        result.candidate is None and c["journal"].get_candidate(result.attempt.attempt_id) is None
    )
    if repair:
        calls = c["provider"].calls
        assert calls[0][0].unit.unit_id == calls[1][0].unit.unit_id
        assert calls[1][1]["repair_kind"] == "syntax"


def test_model_timeout_retains_call_bound_and_unknown_elapsed_value(model_context):
    c = model_context
    c["provider"].fault, c["provider"].at = "timeout", 1
    result = model_controls.run(c)
    assert result.attempt.reason.code == "model_timeout"
    assert result.attempt.reason.limit_name == "model_call_seconds"
    assert result.attempt.reason.configured_limit == c["profile"].limits.model_call_seconds
    assert (
        result.attempt.reason.observed_value is None
    )  # scripted timeout is not a duration measure
    assert result.candidate is None


@pytest.mark.parametrize("remaining,cancel", [(7.0, False), (60.0, False), (7.0, True)])
def test_cardinal_trials_share_one_remaining_page_allowance(monkeypatch, remaining, cancel):
    clock, stop = Clock(), Event()
    monkeypatch.setattr(ocr, "time", clock)
    acquired = routing_controls.acquired()
    settings = routing_controls.profile(page_deadline_seconds=10.0)
    binding = ocr.OCRInput(
        source_sha256=acquired.capture.source_sha256,
        page_number=1,
        input_sha256=ocr.sha256(acquired.preview_png),
        state="rendered_bitmap",
        geometry=acquired.observation.geometry,
    )
    calls = []

    class Probe:
        def run(self, bitmap, settings, **kwargs):
            calls.append(kwargs["deadline"])
            capture = routing_controls.raw_capture(bitmap, settings, ("FIXED",))
            clock.elapsed += 6.0
            if cancel:
                stop.set()
            return capture, ocr.ProbeReceipt(
                pid=123,
                returncode=0,
                elapsed_seconds=0.01,
                output_bytes=1,
                terminated=False,
                reaped=True,
            )

    result = ocr.run_trials(
        acquired.preview_png,
        binding,
        settings,
        rotations=(0, 90, 180, 270),
        deadline=clock.start + remaining,
        cancelled=stop,
        probe=Probe(),
    )
    assert calls == [clock.start + min(remaining, 10.0)] * (1 if cancel else 2)
    assert [t.status for t in result.trials] == (
        ["failed", "not_started", "not_started", "not_started"]
        if cancel
        else ["succeeded", "failed", "not_started", "not_started"]
    )
    assert result.trials[-1].error_code == ("ocr_cancelled" if cancel else "ocr_timeout")


@pytest.mark.parametrize("mode", ["native", "model"])
@pytest.mark.parametrize("fault", ["cancel", "expire"])
def test_commit_boundary_stop_rolls_back_complete_candidate(
    native_environment, model_context, monkeypatch, mode, fault
):
    clock, stop = Clock(), Event()
    monkeypatch.setattr(pipeline, "time", clock)
    journal = native_environment[0] if mode == "native" else model_context["journal"]
    original_publish = journal.publish
    armed = False

    def stop_at_commit(connection):
        nonlocal armed
        if armed:
            armed = False
            if fault == "cancel":
                stop.set()
            else:
                clock.elapsed += 1000.0

    event.listen(journal.engine, "commit", stop_at_commit)

    def publish(*args, **kwargs):
        nonlocal armed
        armed = True
        return original_publish(*args, **kwargs)

    monkeypatch.setattr(journal, "publish", publish)
    try:
        if mode == "native":
            accepted = native_controls.ingest(native_environment)
            result = pipeline.NativePipeline(journal, native_environment[1]).process(
                accepted.document.document_id, native_controls.selected(), cancelled=stop
            )
        else:
            c = model_context
            result = c["stage"].run(
                c["source"],
                c["document"],
                c["attempt"],
                c["observations"],
                c["declarations"],
                c["profile"],
                deadline=clock.start + 300.0,
                cancelled=stop,
            )
    finally:
        event.remove(journal.engine, "commit", stop_at_commit)
    assert result.candidate is None and journal.get_candidate(result.attempt.attempt_id) is None
    assert result.attempt.state == ("interrupted" if fault == "cancel" else "failed")
    assert result.attempt.reason.code == (
        ("attempt_interrupted" if mode == "native" else "model_cancelled")
        if fault == "cancel"
        else "stage_timeout"
    )
    if fault == "expire":
        assert result.attempt.reason.limit_name == "attempt_deadline_seconds"
        assert result.attempt.reason.observed_value >= result.attempt.reason.configured_limit
