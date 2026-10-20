"""Per-page routing with independent native fixtures and fixed OCR; no actual SDK."""

import io
import json
import os
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from PIL import Image
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

from extraction_workbench.adapters import ocr
from extraction_workbench.adapters.pdf import observe_page
from extraction_workbench.artifacts import ArtifactStore
from extraction_workbench.config import DeclaredOCR, LocalAsset, load_profile
from extraction_workbench.contracts import Point
from extraction_workbench.ingestion import Ingester
from extraction_workbench.pipeline import NativePipeline, RoutedPipeline
from extraction_workbench.routing import RoutingError, adapt_ocr, decide_native
from extraction_workbench.storage import Journal, journal_engine
from extraction_workbench.worker import OwnedWorker, OwnershipLock, WorkerError

ROOT = Path(__file__).resolve().parents[2]


def profile(*, declared=False, **limits):
    selected = load_profile(ROOT / "configs/extract-rules.toml")
    updates = {"limits": selected.limits.model_copy(update=limits)}
    if declared:
        updates["ocr"] = DeclaredOCR(
            **{
                **selected.ocr.model_dump(),
                "state": "declared",
                "runtime_version": "3.3.1",
                "assets": (
                    LocalAsset(name="fixed", path="/nonexistent-fixed-model", sha256="0" * 64),
                ),
            }
        )
    return selected.model_copy(update=updates)


def pdf(*, mixed=False, three=False, sparse=False):
    output = io.BytesIO()
    page = canvas.Canvas(output, pagesize=(600, 800), invariant=1)
    page.setFont("Helvetica", 12)
    page.drawString(40, 740, "Sparse" if sparse else "THIS PAGE HAS USABLE NATIVE TEXT 2026")
    page.showPage()
    if mixed:
        bitmap = Image.new("RGB", (600, 800), "white")
        page.drawImage(ImageReader(bitmap), 0, 0, width=600, height=800)
        page.showPage()
    if three:
        page.drawString(40, 740, "THIRD PAGE HAS MORE DIGITAL TEXT")
        page.showPage()
    page.save()
    return output.getvalue()


def acquired(*, sparse=False):
    return observe_page(
        pdf(sparse=sparse),
        page_number=1,
        attempt_id=uuid4(),
        source_artifact_id=uuid4(),
        limits=profile().limits,
    )


@pytest.mark.parametrize(
    "fault,expected",
    [
        ("none", ()),
        ("chars", ("too_few_characters",)),
        ("words", ("too_few_words",)),
        ("printable", ("unprintable_native_text",)),
        ("boxes", ("invalid_native_boxes",)),
        ("corrupt", ("corrupt_native_text",)),
    ],
)
def test_native_policy_inclusive_boundaries_and_reasons(fault, expected):
    page = acquired().observation
    values = {
        "nonspace_characters": 20,
        "word_count": 3,
        "printable_ratio": 0.98,
        "invalid_boxes": 0,
    }
    if fault == "chars":
        values["nonspace_characters"] = 19
    if fault == "words":
        values["word_count"] = 2
    if fault == "printable":
        values["printable_ratio"] = 0.979
    if fault == "boxes":
        values["invalid_boxes"] = 1
    page = page.model_copy(
        update={"routing_signals": page.routing_signals.model_copy(update=values)}
    )
    decision = decide_native(
        page, "bad\ufffdtext" if fault == "corrupt" else "native text", profile().routing
    )
    assert decision.failures == expected
    assert decision.method == ("native" if not expected else "ocr")
    assert decision.signals == page.routing_signals


def test_all_failed_predicates_are_retained():
    page = acquired(sparse=True).observation
    page = page.model_copy(
        update={
            "routing_signals": page.routing_signals.model_copy(
                update={
                    "nonspace_characters": 0,
                    "word_count": 0,
                    "printable_ratio": 0.0,
                    "invalid_boxes": 2,
                }
            )
        }
    )
    assert set(decide_native(page, "(cid: broken", profile().routing).failures) == {
        "too_few_characters",
        "too_few_words",
        "unprintable_native_text",
        "invalid_native_boxes",
        "corrupt_native_text",
    }


def raw_capture(bitmap, settings, texts=(None, "", "x")):
    width, height = ocr.bitmap_info(bitmap, settings)
    polygon = tuple(
        Point(x=x * width, y=y * height)
        for x, y in ((0.1, 0.1), (0.8, 0.1), (0.8, 0.2), (0.1, 0.2))
    )
    return ocr.OCRCapture(
        capture_id=uuid4(),
        adapter_version=ocr.ADAPTER_VERSION,
        bitmap_sha256=ocr.sha256(bitmap),
        width=width,
        height=height,
        coordinate_frame="input-bitmap-pixels",
        detector_polygons=(polygon,) * len(texts),
        regions=tuple(
            ocr.OCRRegion(
                detector_index=i,
                polygon=polygon,
                text=value,
                score=0.001 if value is not None else None,
                recognition_order=i if value is not None else None,
            )
            for i, value in enumerate(texts)
        ),
        identities={"test": "fixed-not-real"},
        canonical_alignment_verified=False,
        proposal_only=True,
    )


def aligned_input(texts=(None, "", "a  b\nc")):
    native = acquired()
    binding = ocr.OCRInput(
        source_sha256=native.capture.source_sha256,
        page_number=1,
        input_sha256=ocr.sha256(native.preview_png),
        state="rendered_bitmap",
        geometry=native.observation.geometry,
    )
    prepared = ocr.prepare_ocr(native.preview_png, binding, profile(), rotation=0)
    aligned = ocr.align_capture(prepared, raw_capture(prepared.bitmap, profile(), texts), profile())
    return native, binding, aligned


def test_ocr_regions_tokens_spans_and_low_scores_are_not_filtered():
    native, binding, aligned = aligned_input()
    observed = adapt_ocr(native.observation, aligned, binding, profile())
    assert observed.method == "paddleocr" and observed.state == "observing"
    assert [r.text for r in observed.regions] == [None, "", "a  b\nc"]
    assert [t.text for t in observed.tokens] == ["a", "b", "c"]
    assert [(t.raw_span.start, t.raw_span.end) for t in observed.tokens] == [(0, 1), (3, 4), (5, 6)]
    assert [r.raw_polygon for r in observed.regions] == [r.source_polygon for r in aligned.regions]
    assert observed.regions[2].recognition_score == 0.001
    assert all(r.observation_id == native.observation.observation_id for r in observed.regions)


@pytest.mark.parametrize("fault", ["source", "page", "bitmap", "geometry"])
def test_alignment_membership_mismatch_is_rejected(fault):
    native, binding, aligned = aligned_input()
    updates = {
        "source": {"source_sha256": "0" * 64},
        "page": {"page_number": 2},
        "bitmap": {"input_sha256": "0" * 64},
        "geometry": {"geometry": binding.geometry.model_copy(update={"bitmap_width": 1})},
    }[fault]
    with pytest.raises(RoutingError):
        adapt_ocr(native.observation, aligned, binding.model_copy(update=updates), profile())


@pytest.mark.parametrize("texts", [(None, "", " "), ("",), (None,)])
def test_empty_ocr_fails_without_manufactured_text(texts):
    native, binding, aligned = aligned_input(texts)
    with pytest.raises(RoutingError, match="no_usable_text"):
        adapt_ocr(native.observation, aligned, binding, profile())


def test_token_limit_is_failure_not_trimming():
    native, binding, aligned = aligned_input(("a b c",))
    with pytest.raises(RoutingError, match="observation_limit_exceeded"):
        adapt_ocr(native.observation, aligned, binding, profile(max_page_tokens=2))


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


class FixedProbe(ocr.OCRProbe):
    def __init__(self, *, failure=None, texts=(None, "", "SCANNED SECOND PAGE 022")):
        self.calls = []
        self.failure = failure
        self.texts = texts

    def run(self, bitmap, settings, *, deadline=None, cancelled=None, lock_fd=None):
        assert lock_fd is not None
        os.fstat(lock_fd)
        self.calls.append((deadline, lock_fd, settings.configuration_sha256))
        receipt = ocr.ProbeReceipt(
            pid=123,
            returncode=0,
            elapsed_seconds=0.01,
            output_bytes=1,
            terminated=False,
            reaped=True,
        )
        if self.failure:
            raise ocr.OCRError(self.failure, receipt=receipt, diagnostic_type="fixed")
        return raw_capture(bitmap, settings, self.texts), receipt


def run(environment, *, settings=None, probe=None, legacy=False, **pdf_options):
    journal, files, _ = environment
    settings = settings or profile(declared=True)
    receipt = Ingester(files, journal, settings.limits).ingest(
        (pdf(**pdf_options),), original_filename="routing.pdf"
    )
    pipeline = (
        NativePipeline(journal, files)
        if legacy
        else RoutedPipeline(journal, files, ocr_probe=probe)
    )
    return pipeline.process(receipt.document.document_id, settings)


def diagnostics(environment, result):
    journal, files, _ = environment
    found = []
    for artifact in result.artifacts:
        if artifact.media_type == "application/json":
            import json

            found.append(
                json.loads(
                    files.read_bytes(
                        artifact.artifact_id, lookup=journal.get_artifact, max_bytes=20_000_000
                    )
                )
            )
    return found


def test_mixed_pages_select_independently_and_retain_native_and_ocr(environment):
    probe = FixedProbe()
    result = run(environment, probe=probe, mixed=True)
    assert [p.method for p in result.observations] == ["native", "paddleocr"]
    assert [p.state for p in result.observations] == ["observed", "observed"]
    assert len(probe.calls) == 1
    records = diagnostics(environment, result)
    assert (
        sum(isinstance(r, dict) and r.get("version") == "extract-routing-v1" for r in records) == 2
    )
    assert any(
        isinstance(r, dict) and r.get("version") == "extract-ocr-trials-bound-v1" for r in records
    )
    assert result.candidate is None  # This independent text fixture is deliberately not an invoice.
    assert result.attempt.reason.code == "unclassifiable_document"
    assert environment[0].get_candidate(result.attempt.attempt_id) is None


def test_usable_native_does_not_require_ocr_assets_or_imports(environment, monkeypatch):
    monkeypatch.setattr(
        ocr.OCRProbe, "run", lambda *a, **k: pytest.fail("native must not invoke OCR")
    )
    result = run(environment, settings=profile(), mixed=False)
    assert result.observations[0].state == "observed" and result.observations[0].method == "native"


@pytest.mark.parametrize("fault", ["unprovisioned", "ocr_provider_failed", "empty"])
def test_required_ocr_failure_keeps_first_page_and_pending_coverage(environment, fault):
    settings = profile(declared=fault != "unprovisioned")
    probe = FixedProbe(
        failure="ocr_provider_failed" if fault == "ocr_provider_failed" else None,
        texts=(None, "", " ") if fault == "empty" else ("ok",),
    )
    result = run(environment, settings=settings, probe=probe, mixed=True, three=True)
    assert result.candidate is None
    assert [p.state for p in result.observations] == ["observed", "failed", "pending"]
    assert len(result.observations[1].source_artifact_ids) >= 4
    assert result.attempt.reason.code == (
        "no_usable_text" if fault == "empty" else "provider_unavailable"
    )
    if fault == "unprovisioned":
        assert not probe.calls
    assert environment[0].get_candidate(result.attempt.attempt_id) is None


def test_legacy_native_path_still_fails_at_native_unusable_text(environment):
    result = run(environment, legacy=True, mixed=True, settings=profile())
    assert result.attempt.reason.code == "no_usable_text"
    assert result.observations[1].method == "native"


def test_native_and_ocr_receive_same_absolute_page_deadline(environment):
    class RecordingWorker(OwnedWorker):
        def __init__(self):
            self.native_deadlines = []

        def run(self, request, **kwargs):
            if request.operation == "native":
                self.native_deadlines.append(kwargs["deadline"])
                time.sleep(0.08)
            return super().run(request, **kwargs)

    journal, files, _ = environment
    settings = profile(declared=True)
    accepted = Ingester(files, journal, settings.limits).ingest(
        (pdf(mixed=True),), original_filename="mixed.pdf"
    )
    worker = RecordingWorker()
    probe = FixedProbe()
    result = RoutedPipeline(journal, files, worker=worker, ocr_probe=probe).process(
        accepted.document.document_id, settings
    )
    assert result.observations[1].state == "observed"
    assert probe.calls[0][0] == worker.native_deadlines[1]


@pytest.mark.parametrize("descriptor", [True, -1, 1000000])
def test_invalid_ocr_lock_descriptor_never_spawns(descriptor, monkeypatch):
    monkeypatch.setattr(
        ocr.subprocess, "Popen", lambda *a, **k: pytest.fail("invalid lock must not spawn")
    )
    with pytest.raises(ocr.OCRError, match="ocr_invalid_lock"):
        ocr.OCRProbe().run(b"", profile(), lock_fd=descriptor)


def business_pdf():
    output = io.BytesIO()
    page = canvas.Canvas(output, pagesize=(600, 800), invariant=1)
    page.setFont("Helvetica", 10)
    for value, x, y in [
        ("Invoice RT-022", 40, 760),
        ("Vendor: Routed Test Inc", 40, 735),
        ("Date: 2026-10-20", 40, 710),
        ("Currency: USD", 40, 685),
        ("Description", 40, 650),
        ("Qty", 300, 650),
        ("Unit Price", 380, 650),
        ("Amount", 480, 650),
        ("Steel bolt", 40, 620),
        ("2", 310, 620),
        ("10.00", 400, 620),
        ("20.00", 500, 620),
        ("Subtotal: 20.00", 40, 560),
        ("Tax: 0.00", 40, 535),
        ("Total: 20.00", 40, 510),
    ]:
        page.drawString(x, y, value)
    page.showPage()
    page.save()
    return output.getvalue()


def test_routed_entry_can_publish_native_candidate_with_complete_coverage(environment, monkeypatch):
    journal, files, _ = environment
    monkeypatch.setattr(ocr.OCRProbe, "run", lambda *a, **k: pytest.fail("native only"))
    settings = profile()
    accepted = Ingester(files, journal, settings.limits).ingest(
        (business_pdf(),), original_filename="business.pdf"
    )
    result = RoutedPipeline(journal, files).process(accepted.document.document_id, settings)
    assert result.attempt.state == "succeeded" and result.candidate is not None
    assert result.candidate.printed_total.value == "20.00"
    assert journal.get_candidate(result.attempt.attempt_id) is not None
    assert result.candidate.page_outcomes[0].method == "native"
    assert "extract-routed-pipeline-v1" in result.attempt.version_manifest.identities[0].version


class ScriptProbe(ocr.OCRProbe):
    def __init__(self, script):
        self.script = script

    def _command(self, arguments):
        return (sys.executable, "-c", self.script, *arguments)


@pytest.mark.parametrize("fault", ["timeout", "cancel", "crash", "overflow"])
def test_pipeline_owned_ocr_faults_retain_diagnostics_and_no_candidate(environment, fault):
    journal, files, _ = environment
    settings = profile(declared=True, page_deadline_seconds=2.0)
    accepted = Ingester(files, journal, settings.limits).ingest(
        (pdf(mixed=True, three=True),), original_filename="mixed.pdf"
    )
    cancellation = threading.Event()

    class FaultProbe(ScriptProbe):
        def run(self, *args, **kwargs):
            timer = threading.Timer(0.15, cancellation.set) if fault == "cancel" else None
            if timer:
                timer.start()
            try:
                return super().run(*args, **kwargs)
            finally:
                if timer:
                    timer.cancel()
                    timer.join()

    script = {
        "timeout": "import time;time.sleep(30)",
        "cancel": "import time;time.sleep(30)",
        "crash": "import os;os._exit(7)",
        "overflow": "import os,sys;os.write(int(sys.argv[2]),b'x'*300000)",
    }[fault]
    result = RoutedPipeline(journal, files, ocr_probe=FaultProbe(script)).process(
        accepted.document.document_id, settings, cancelled=cancellation
    )
    assert result.candidate is None
    assert [p.state for p in result.observations] == ["observed", "failed", "pending"]
    assert result.workers[-1].reaped and result.workers[-1].returncode is not None
    assert (
        result.attempt.reason.code
        == {
            "timeout": "stage_timeout",
            "cancel": "attempt_interrupted",
            "crash": "provider_unavailable",
            "overflow": "response_limit_exceeded",
        }[fault]
    )
    records = diagnostics(environment, result)
    bound = [
        r
        for r in records
        if isinstance(r, dict) and r.get("version") == "extract-ocr-trials-bound-v1"
    ]
    assert len(bound) == 1 and bound[0]["trials"]["status"] == "incomplete"
    assert bound[0]["trials"]["trials"][0]["receipt"]["reaped"]
    assert journal.get_candidate(result.attempt.attempt_id) is None


def test_ocr_child_retains_inherited_lock_after_parent_is_killed(tmp_path):
    marker = tmp_path / "child.json"
    lock = tmp_path / "owned.lock"
    child_script = (
        "import json,os,sys,time;fd=int(sys.argv[5]);"
        f"open({str(marker)!r},'w').write(json.dumps(dict(pid=os.getpid(),parent=os.getppid(),group=os.getpgrp(),inode=os.fstat(fd).st_ino)));"
        "time.sleep(30)"
    )
    harness = (
        "from pathlib import Path\n"
        "import sys\n"
        "from extraction_workbench.adapters.ocr import OCRProbe\n"
        "from extraction_workbench.config import load_profile\n"
        "from extraction_workbench.worker import OwnershipLock\n"
        f"script={child_script!r}\n"
        "class Probe(OCRProbe):\n"
        " def _command(self,args): return (sys.executable,'-c',script,*args)\n"
        f"with OwnershipLock(Path({str(lock)!r})) as owner:\n"
        " Probe().run(b'',load_profile(Path('configs/extract-rules.toml')),"
        "lock_fd=owner.descriptor)\n"
    )
    parent = subprocess.Popen(
        (sys.executable, "-c", harness),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    child = None
    try:
        end = time.monotonic() + 5
        while not marker.exists() and time.monotonic() < end:
            assert parent.poll() is None
            time.sleep(0.01)
        record = json.loads(marker.read_text())
        child = record["pid"]
        assert record["parent"] == parent.pid and record["group"] == child
        assert record["inode"] == lock.stat().st_ino
        parent.kill()
        parent.wait(timeout=3)
        with pytest.raises(WorkerError, match="processing_busy"):
            with OwnershipLock(lock):
                pass
        os.killpg(child, signal.SIGKILL)
        child = None
        end = time.monotonic() + 3
        while True:
            try:
                with OwnershipLock(lock):
                    break
            except WorkerError:
                assert time.monotonic() < end
                time.sleep(0.01)
    finally:
        if parent.poll() is None:
            parent.kill()
        parent.wait(timeout=3)
        if child is not None:
            try:
                os.killpg(child, signal.SIGKILL)
            except ProcessLookupError:
                pass


def test_pipe_is_not_an_ocr_ownership_descriptor(monkeypatch):
    reader, writer = os.pipe()
    try:
        monkeypatch.setattr(ocr.subprocess, "Popen", lambda *a, **k: pytest.fail("pipe lock"))
        with pytest.raises(ocr.OCRError, match="ocr_invalid_lock"):
            ocr.OCRProbe().run(b"", profile(), lock_fd=reader)
    finally:
        os.close(reader)
        os.close(writer)


@pytest.mark.parametrize("limit,value", [("max_page_regions", 2), ("max_page_characters", 3)])
def test_profile_observation_limits_are_explicit_failures(limit, value):
    native, binding, aligned = aligned_input((None, "", "four"))
    with pytest.raises(RoutingError, match="observation_limit_exceeded") as error:
        adapt_ocr(native.observation, aligned, binding, profile(**{limit: value}))
    assert error.value.limit_name == limit and error.value.observed_value > value


@pytest.mark.parametrize("fault", ["sparse", "corrupt", "boxes", "printable"])
def test_suspect_native_page_routes_to_ocr_and_retains_original_signals(environment, fault):
    class SuspectWorker(OwnedWorker):
        def run(self, request, **kwargs):
            reply, receipt = super().run(request, **kwargs)
            if request.operation == "native":
                if fault == "corrupt":
                    reply = reply.model_copy(
                        update={
                            "capture": reply.capture.model_copy(
                                update={"raw_text": "bad\ufffdtext"}
                            )
                        }
                    )
                elif fault in {"boxes", "printable"}:
                    signals = reply.observation.routing_signals.model_copy(
                        update={"invalid_boxes": 1}
                        if fault == "boxes"
                        else {"printable_ratio": 0.5}
                    )
                    reply = reply.model_copy(
                        update={
                            "observation": reply.observation.model_copy(
                                update={"routing_signals": signals}
                            )
                        }
                    )
            return reply, receipt

    journal, files, _ = environment
    selected = profile(declared=True)
    accepted = Ingester(files, journal, selected.limits).ingest(
        (pdf(sparse=fault == "sparse"),), original_filename="suspect.pdf"
    )
    probe = FixedProbe(texts=(None, "", "x"))
    result = RoutedPipeline(journal, files, worker=SuspectWorker(), ocr_probe=probe).process(
        accepted.document.document_id, selected
    )
    assert (
        result.observations[0].state == "observed" and result.observations[0].method == "paddleocr"
    )
    assert len(probe.calls) == 1
    record = next(
        r
        for r in diagnostics(environment, result)
        if isinstance(r, dict) and r.get("version") == "extract-routing-v1"
    )
    assert record["native"]["method"] == "native" and record["decision"]["method"] == "ocr"
    assert record["native"]["text"] != result.observations[0].text


@pytest.mark.parametrize("fault", ["bitmap", "parser"])
def test_invalid_input_cannot_be_repaired_by_silent_ocr_fallback(environment, fault):
    from extraction_workbench.worker import ErrorReply

    class FaultWorker(OwnedWorker):
        def run(self, request, **kwargs):
            reply, receipt = super().run(request, **kwargs)
            if request.operation == "native":
                if fault == "parser":
                    reply = ErrorReply(
                        kind="error",
                        code="invalid_geometry",
                        limit_name=None,
                        configured_limit=None,
                        observed_value=None,
                    )
                else:
                    reply = reply.model_copy(update={"preview_base64": "Y29ycnVwdA=="})
            return reply, receipt

    journal, files, _ = environment
    selected = profile(declared=True)
    accepted = Ingester(files, journal, selected.limits).ingest(
        (pdf(sparse=True),), original_filename="fault.pdf"
    )
    probe = FixedProbe()
    result = RoutedPipeline(journal, files, worker=FaultWorker(), ocr_probe=probe).process(
        accepted.document.document_id, selected
    )
    assert (
        result.observations[0].state == "failed"
        and result.attempt.reason.code == "invalid_geometry"
    )
    assert not probe.calls and result.candidate is None


@pytest.mark.real_ocr
def test_real_mixed_page_routing_drill():
    """Learner-owned generation, fresh runtime migration and real OCR; no corpus labels."""

    config_path = os.environ.get("EXTRACT_OCR_PROFILE")
    output_path = os.environ.get("EXTRACT_ROUTING_DRILL_OUTPUT")
    assert config_path and output_path, "Set the explicit OCR profile and a new absent drill root."
    output = ocr.plain(Path(output_path))
    assert ROOT / "var" in output.parents, "Use a new output directory under project var."
    _run_mixed_drill(Path(config_path), output)


def _run_mixed_drill(config_path, output):
    """Shared artifact contract, exercised with fixed OCR only in disposable test storage."""
    from PIL import ImageDraw, ImageFont

    output.mkdir(mode=0o700)
    selected = load_profile(Path(config_path))
    ocr.write_new(output / "profile.toml", Path(config_path).read_bytes())
    image = Image.new("RGB", (1200, 1600), "white")
    painter = ImageDraw.Draw(image)
    font = ImageFont.load_default(size=48)
    phrases = ("SCANNED SECOND PAGE 022", "TOTAL USD 246.80")
    for y, phrase in zip((200, 700), phrases, strict=True):
        painter.text((100, y), phrase, font=font, fill="black")
    buffer = io.BytesIO()
    document = canvas.Canvas(buffer, pagesize=(600, 800), invariant=1)
    document.setFont("Helvetica", 18)
    document.drawString(40, 720, "NATIVE PAGE FOR ROUTING CHECK 022")
    document.showPage()
    document.drawImage(ImageReader(image), 0, 0, width=600, height=800)
    document.showPage()
    document.save()
    source = buffer.getvalue()
    ocr.write_new(output / "input.pdf", source)
    engine = journal_engine(output / "journal.sqlite")
    config = Config(str(ROOT / "alembic.ini"))
    try:
        with engine.begin() as connection:
            config.attributes["connection"] = connection
            command.upgrade(config, "head")
        journal = Journal(engine)
        with ArtifactStore(output / "files", create=True) as files:
            accepted = Ingester(files, journal, selected.limits).ingest(
                (source,), original_filename="mixed-routing-drill.pdf"
            )
            result = RoutedPipeline(journal, files).process(accepted.document.document_id, selected)
            ocr.write_new(output / "result.json", result.model_dump_json(indent=2).encode())
            for page in result.observations:
                for artifact_id in page.source_artifact_ids:
                    artifact = journal.artifact_for_attempt(result.attempt.attempt_id, artifact_id)
                    if artifact is not None and artifact.media_type == "image/png":
                        bitmap = files.read_bytes(
                            artifact_id, lookup=journal.get_artifact, max_bytes=100_000_000
                        )
                        ocr.write_new(output / f"page-{page.page_number}.png", bitmap)
                        with Image.open(io.BytesIO(bitmap)) as opened:
                            overlay = opened.convert("RGB")
                        draw = ImageDraw.Draw(overlay)
                        for region in page.regions:
                            box = region.canonical_bbox
                            draw.rectangle(
                                (
                                    box.x0 * overlay.width,
                                    box.y0 * overlay.height,
                                    box.x1 * overlay.width,
                                    box.y1 * overlay.height,
                                ),
                                outline="blue",
                                width=3,
                            )
                        painted = io.BytesIO()
                        overlay.save(painted, format="PNG")
                        ocr.write_new(
                            output / f"page-{page.page_number}-overlay.png", painted.getvalue()
                        )
                        break  # The displayed preview precedes any alternate OCR input PNG.
    finally:
        engine.dispose()
    methods = [page.method for page in result.observations]
    states = [page.state for page in result.observations]
    recognized = " ".join(
        " ".join((r.text or "").upper().split()) for r in result.observations[1].regions
    )
    text_check = all(phrase in recognized for phrase in phrases)
    routing_passed = (
        methods == ["native", "paddleocr"] and states == ["observed", "observed"] and text_check
    )
    html = (
        '<!doctype html><html lang="en"><meta charset="utf-8"><title>T022 routing drill</title>'
        "<style>body{font:16px system-ui;margin:2rem}img{max-width:95%;max-height:1100px}</style>"
        "<h1>T022 routing drill: visual review pending</h1>"
        "<p>Blue boxes must enclose the complete corresponding text. Page one uses native text; "
        "page two uses OCR. This technical fixture is not an invoice: downstream classification "
        "failure remains recorded, and no complete document proposal is claimed.</p>"
        '<h2>Page one</h2><a href="page-1-overlay.png">'
        '<img src="page-1-overlay.png" alt="Page one"></a>'
        '<h2>Page two</h2><a href="page-2-overlay.png">'
        '<img src="page-2-overlay.png" alt="Page two"></a>'
    )
    ocr.write_new(output / "index.html", html.encode())
    receipt = {
        "version": "extract-routing-drill-v1",
        "routing_gate": "passed" if routing_passed else "failed",
        "document_id": str(accepted.document.document_id),
        "attempt_id": str(result.attempt.attempt_id),
        "configuration_sha256": selected.configuration_sha256,
        "source_sha256": ocr.sha256(source),
        "methods": methods,
        "states": states,
        "text_check": text_check,
        "attempt_state": result.attempt.state,
        "attempt_error": result.attempt.reason.code if result.attempt.reason else None,
        "candidate_available": result.candidate is not None,
        "proposal_only": True,
        "approval_available": False,
        "visual_review": "pending",
        "scope": "one synthetic mixed document; page routing and text only",
        "code_sha256": {
            name: ocr.sha256((ROOT / "src/extraction_workbench" / name).read_bytes())
            for name in ("routing.py", "pipeline.py", "adapters/ocr.py")
        },
        "lock_sha256": ocr.sha256((ROOT / "uv.lock").read_bytes()),
        "files": {
            str(p.relative_to(output)): ocr.sha256(p.read_bytes())
            for p in sorted(output.rglob("*"))
            if p.is_file()
        },
    }
    ocr.write_new(output / "READY.json", ocr.encoded(receipt))
    assert routing_passed, receipt
    assert result.candidate is None and result.attempt.state == "failed", receipt
    assert result.attempt.reason.code == "unclassifiable_document", receipt


@pytest.mark.parametrize("failed", [False, True])
def test_drill_artifact_contract_uses_fixed_ocr_in_disposable_storage(
    monkeypatch, tmp_path, failed
):
    monkeypatch.setattr(
        "extraction_workbench.pipeline.OCRProbe",
        lambda: FixedProbe(
            failure="ocr_provider_failed" if failed else None,
            texts=("SCANNED SECOND PAGE 022", "TOTAL USD 246.80"),
        ),
    )
    config = tmp_path / "fake-profile.toml"
    config.write_bytes(ocr.profile_bytes(profile(declared=True)))
    output = tmp_path / "simulated-drill"
    if failed:
        with pytest.raises(AssertionError):
            _run_mixed_drill(config, output)
    else:
        _run_mixed_drill(config, output)
    receipt = json.loads((output / "READY.json").read_text())
    assert receipt["routing_gate"] == ("failed" if failed else "passed")
    assert receipt["visual_review"] == "pending" and not receipt["candidate_available"]
    for name, digest in receipt["files"].items():
        assert ocr.sha256((output / name).read_bytes()) == digest
    with pytest.raises(FileExistsError):
        _run_mixed_drill(config, output)


def test_routed_native_timeout_reports_actual_sixty_second_cap(environment):
    class TimeoutWorker(OwnedWorker):
        def run(self, request, **kwargs):
            raise WorkerError(
                "stage_timeout",
                limit_name=kwargs["limit_name"],
                configured_limit=kwargs["configured_limit"],
                observed_value=kwargs["configured_limit"] + 0.01,
            )

    journal, files, _ = environment
    selected = profile(page_deadline_seconds=120.0)
    accepted = Ingester(files, journal, selected.limits).ingest(
        (pdf(),), original_filename="cap.pdf"
    )
    result = RoutedPipeline(journal, files, worker=TimeoutWorker()).process(
        accepted.document.document_id, selected
    )
    assert result.attempt.reason.code == "stage_timeout"
    assert result.attempt.reason.limit_name == "page_deadline_seconds"
    assert result.attempt.reason.configured_limit == 60.0
    assert result.attempt.reason.observed_value == 60.01
