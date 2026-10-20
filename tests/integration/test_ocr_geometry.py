"""Independent pixel landmarks and fixed providers; real audit is explicitly selected."""

import io
import os
import sys
import threading
from pathlib import Path
from uuid import uuid4

import pytest
from PIL import Image

from extraction_workbench.adapters import ocr
from extraction_workbench.config import load_profile
from extraction_workbench.contracts import AffineTransform, PageGeometry, Point
from extraction_workbench.evidence import (
    apply_transform,
    compose_transforms,
    exif_pixel_transform,
    inverse_transform,
    page_transform,
)


def profile():
    return load_profile(Path("configs/extract-rules.toml"))


def png(image, orientation=1):
    output = io.BytesIO()
    exif = Image.Exif()
    exif[274] = orientation
    image.save(output, format="PNG", exif=exif)
    return output.getvalue()


def image_input(orientation=1, *, state="encoded_source", image=None):
    image = image or Image.new("RGB", (80, 40), "white")
    payload = png(image, orientation)
    transform, width, height = exif_pixel_transform(*image.size, orientation)
    normalized = compose_transforms(
        (transform, AffineTransform(a=1 / width, b=0.0, c=0.0, d=1 / height, e=0.0, f=0.0))
    )
    geometry = PageGeometry(
        source_width=float(image.width),
        source_height=float(image.height),
        source_frame="image_top_left_pixels",
        crop_box=None,
        rotation=0,
        bitmap_width=width,
        bitmap_height=height,
        render_dpi=150,
        source_to_canonical=normalized,
        preprocessing_transforms=(),
        orientation_normalized=orientation != 1,
    )
    binding = ocr.OCRInput(
        source_sha256=ocr.sha256(payload),
        page_number=1,
        input_sha256=ocr.sha256(payload),
        state=state,
        geometry=geometry,
    )
    return payload, binding


# Expected positions of the red top-left pixel after each independent EXIF action.
@pytest.mark.parametrize(
    "orientation,position,size",
    [
        (1, (0, 0), (8, 4)),
        (2, (7, 0), (8, 4)),
        (3, (7, 3), (8, 4)),
        (4, (0, 3), (8, 4)),
        (5, (0, 0), (4, 8)),
        (6, (3, 0), (4, 8)),
        (7, (3, 7), (4, 8)),
        (8, (0, 7), (4, 8)),
    ],
)
def test_all_exif_pixels_and_continuous_centers(orientation, position, size):
    source = Image.new("RGB", (8, 4), "white")
    source.putpixel((0, 0), (255, 0, 0))
    payload, binding = image_input(orientation, image=source)
    prepared = ocr.prepare_ocr(payload, binding, profile(), rotation=0)
    with Image.open(io.BytesIO(prepared.bitmap)) as actual:
        assert actual.size == size
        assert actual.getpixel(position) == (255, 0, 0)
        assert actual.getexif().get(274, 1) == 1
    mapped = apply_transform(prepared.geometry.source_to_ocr, Point(x=0.5, y=0.5))
    assert (mapped.x, mapped.y) == (position[0] + 0.5, position[1] + 0.5)
    restored = apply_transform(prepared.geometry.ocr_to_source, mapped)
    assert (restored.x, restored.y) == (0.5, 0.5)
    assert prepared.geometry.input.source_sha256 == binding.source_sha256


@pytest.mark.parametrize(
    "rotation,expected",
    [
        (0, (10.0, 5.0)),
        (90, (35.0, 10.0)),
        (180, (70.0, 35.0)),
        (270, (5.0, 70.0)),
    ],
)
def test_cardinal_maps_and_inverse(rotation, expected):
    payload, binding = image_input()
    prepared = ocr.prepare_ocr(payload, binding, profile(), rotation=rotation)
    point = apply_transform(prepared.geometry.source_to_ocr, Point(x=10.0, y=5.0))
    assert (point.x, point.y) == expected
    back = apply_transform(prepared.geometry.ocr_to_source, point)
    assert (back.x, back.y) == (10.0, 5.0)


def test_crop_scale_then_rotation_order():
    payload, binding = image_input(2)
    prepared = ocr.prepare_ocr(
        payload, binding, profile(), rotation=90, crop=(10, 4, 70, 36), size=(120, 64)
    )
    # source (60,12) -> reflect (20,12) -> crop (10,8) -> scale (20,16)
    # -> clockwise rotation (48,20). Reflection and rotation do not commute.
    point = apply_transform(prepared.geometry.source_to_ocr, Point(x=60.0, y=12.0))
    assert (point.x, point.y) == pytest.approx((48.0, 20.0))
    assert [s.to_frame for s in prepared.geometry.steps] == [
        "input-pixels",
        "crop-pixels",
        "scaled-pixels",
        "ocr-pixels",
    ]
    assert (prepared.geometry.width, prepared.geometry.height) == (64, 120)


def test_rendered_bitmap_uses_existing_composite_once():
    source, original = image_input(7)
    first = ocr.prepare_ocr(source, original, profile(), rotation=0)
    # Already normalized bitmap has swapped dimensions and no EXIF metadata.
    rendered = original.model_copy(
        update={"state": "rendered_bitmap", "input_sha256": ocr.sha256(first.bitmap)}
    )
    second = ocr.prepare_ocr(first.bitmap, rendered, profile(), rotation=0)
    assert second.bitmap == first.bitmap
    assert second.geometry.source_to_ocr == first.geometry.source_to_ocr


def test_transparent_source_matches_white_display_background():
    image = Image.new("RGBA", (80, 40), (0, 0, 0, 0))
    image.putpixel((10, 10), (255, 0, 0, 255))
    payload, binding = image_input(image=image)
    prepared = ocr.prepare_ocr(payload, binding, profile(), rotation=0)
    with Image.open(io.BytesIO(prepared.bitmap)) as actual:
        assert actual.getpixel((0, 0)) == (255, 255, 255)
        assert actual.getpixel((10, 10)) == (255, 0, 0)


def test_invalid_original_exif_metadata():
    payload, binding = image_input()
    payload = png(Image.new("RGB", (80, 40)), 9)
    binding = binding.model_copy(
        update={"input_sha256": ocr.sha256(payload), "source_sha256": ocr.sha256(payload)}
    )
    with pytest.raises(ocr.OCRError, match="ocr_invalid_geometry"):
        ocr.prepare_ocr(payload, binding, profile(), rotation=0)


def fake_capture(bitmap, settings, texts=("", None, "low")):
    width, height = ocr.bitmap_info(bitmap, settings)
    # Skewed quad extrema occur at all four corners, not just first/third.
    polygon = tuple(
        Point(x=x * width, y=y * height)
        for x, y in ((0.2, 0.4), (0.5, 0.1), (0.8, 0.6), (0.3, 0.9))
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
                text=text,
                score=0.001 if text is not None else None,
                recognition_order=i if text is not None else None,
            )
            for i, text in enumerate(texts)
        ),
        identities={"provider": "fixed"},
        canonical_alignment_verified=False,
        proposal_only=True,
    )


def test_alignment_preserves_raw_and_every_corner_with_membership():
    payload, binding = image_input(2)
    prepared = ocr.prepare_ocr(payload, binding, profile(), rotation=90)
    raw = fake_capture(prepared.bitmap, profile())
    aligned = ocr.align_capture(prepared, raw, profile())
    assert aligned.raw == raw and raw.canonical_alignment_verified is False
    assert [r.text for r in aligned.raw.regions] == ["", None, "low"]
    assert len(aligned.regions) == 3
    box = aligned.regions[0].canonical_bbox
    # Undo clockwise rotation on unit square: (u,v)->(v,1-u).
    assert (box.x0, box.y0, box.x1, box.y1) == pytest.approx((0.1, 0.2, 0.9, 0.8))
    assert aligned.geometry.input.page_number == 1
    assert aligned.geometry.input.source_sha256 == binding.source_sha256
    assert len(aligned.regions[0].source_polygon) == 4


@pytest.mark.parametrize("fault", ["hash", "dimensions", "polygon", "join", "limit"])
def test_alignment_rejects_wrong_bitmap_and_geometry(fault):
    payload, binding = image_input()
    prepared = ocr.prepare_ocr(payload, binding, profile(), rotation=0)
    raw = fake_capture(prepared.bitmap, profile())
    data = raw.model_dump()
    if fault == "hash":
        data["bitmap_sha256"] = "0" * 64
    elif fault == "dimensions":
        data["width"] += 1
    elif fault == "polygon":
        data["regions"][0]["polygon"][0]["x"] = -1.0
    elif fault == "join":
        data["regions"][0]["detector_index"] = 2
    else:
        data["regions"][0]["text"] = "a" * (profile().limits.max_page_characters + 1)
    with pytest.raises(ocr.OCRError):
        ocr.align_capture(prepared, ocr.OCRCapture.model_validate(data), profile())


@pytest.mark.parametrize(
    "kwargs",
    [
        {"rotation": 45},
        {"rotation": True},
        {"crop": (0, 0, 81, 40)},
        {"crop": (0, 0, 0, 10)},
        {"size": (6001, 1)},
        {"size": (True, 40)},
    ],
)
def test_invalid_preparation(kwargs):
    payload, binding = image_input()
    with pytest.raises(ocr.OCRError):
        ocr.prepare_ocr(payload, binding, profile(), **({"rotation": 0} | kwargs))


@pytest.mark.parametrize("orientation", [0, 9, True, 1.5])
def test_invalid_exif_transform(orientation):
    with pytest.raises(ValueError):
        exif_pixel_transform(80, 40, orientation)


def test_input_identity_and_explicit_state_are_checked():
    payload, binding = image_input(6)
    with pytest.raises(ocr.OCRError):
        ocr.prepare_ocr(payload + b"extra", binding, profile(), rotation=0)
    with pytest.raises(ocr.OCRError):
        ocr.prepare_ocr(
            payload, binding.model_copy(update={"state": "rendered_bitmap"}), profile(), rotation=0
        )


class FixedProbe(ocr.OCRProbe):
    def __init__(self, clock=None, delay=0.0, fail_at=None, cancellation=None):
        self.calls = []
        self.clock, self.delay, self.fail_at = clock, delay, fail_at
        self.cancellation = cancellation

    def run(self, bitmap, settings, *, cancelled=None, deadline=None):
        self.calls.append((deadline, settings.configuration_sha256))
        if self.clock is not None:
            self.clock[0] += self.delay
        receipt = ocr.ProbeReceipt(
            pid=123,
            returncode=0,
            elapsed_seconds=self.delay,
            output_bytes=1,
            terminated=False,
            reaped=True,
        )
        if self.fail_at == len(self.calls):
            raise ocr.OCRError("ocr_provider_failed", receipt=receipt, diagnostic_type="fixed")
        if self.cancellation is not None:
            self.cancellation.set()
        return fake_capture(bitmap, settings), receipt


@pytest.mark.parametrize("rotations", [(), (0, 0), (45,), (True,), (0, 90, 180, 270, 360)])
def test_invalid_trial_requests(rotations):
    payload, binding = image_input()
    with pytest.raises(ocr.OCRError):
        ocr.run_trials(payload, binding, profile(), rotations=rotations, probe=FixedProbe())


def test_explicit_selection_only_and_retention():
    payload, binding = image_input()
    batch = ocr.run_trials(payload, binding, profile(), rotations=(90, 0), probe=FixedProbe())
    assert batch.status == "complete"
    assert [t.rotation for t in batch.trials] == [90, 0]
    assert ocr.select_trial(batch, 0) == batch.trials[1].aligned
    with pytest.raises(ocr.OCRError):
        ocr.select_trial(batch, 270)


def test_shared_deadline_includes_preparation_and_all_startups(monkeypatch):
    payload, binding = image_input()
    clock = [100.0]
    monkeypatch.setattr(ocr.time, "monotonic", lambda: clock[0])
    original = ocr.prepare_ocr

    def slow(*args, **kwargs):
        clock[0] += 2.0
        return original(*args, **kwargs)

    monkeypatch.setattr(ocr, "prepare_ocr", slow)
    provider = FixedProbe(clock, 8.0)
    settings = profile()
    batch = ocr.run_trials(
        payload, binding, settings, rotations=(0, 90, 180, 270), deadline=125.0, probe=provider
    )
    assert provider.calls == [(125.0, settings.configuration_sha256)] * 3
    assert batch.status == "incomplete"
    assert [t.status for t in batch.trials] == ["succeeded", "succeeded", "failed", "not_started"]
    assert batch.trials[0].aligned is not None
    assert batch.trials[2].error_code == "ocr_timeout"
    assert batch.trials[2].receipt is not None
    with pytest.raises(ocr.OCRError):
        ocr.select_trial(batch, 0)


@pytest.mark.parametrize("fault", ["cancel", "provider", "preparation_timeout"])
def test_partial_outcomes_and_safe_diagnostics(fault, monkeypatch):
    payload, binding = image_input()
    cancellation = threading.Event()
    provider = FixedProbe(
        fail_at=2 if fault == "provider" else None,
        cancellation=cancellation if fault == "cancel" else None,
    )
    if fault == "preparation_timeout":
        clock = [100.0]
        monkeypatch.setattr(ocr.time, "monotonic", lambda: clock[0])
        original = ocr.prepare_ocr

        def slow(*args, **kwargs):
            clock[0] += 61.0
            return original(*args, **kwargs)

        monkeypatch.setattr(ocr, "prepare_ocr", slow)
    batch = ocr.run_trials(
        payload, binding, profile(), rotations=(0, 90, 180), probe=provider, cancelled=cancellation
    )
    assert batch.status == "incomplete" and len(batch.trials) == 3
    if fault == "provider":
        assert batch.trials[0].aligned is not None
        assert batch.trials[1].diagnostic_type == "fixed"
    if fault == "cancel":
        assert len(provider.calls) == 1
    if fault == "preparation_timeout":
        assert not provider.calls
        assert batch.trials[0].error_code == "ocr_timeout"


def test_cancellation_between_trials_keeps_completed_capture():
    payload, binding = image_input()
    cancellation = threading.Event()
    prepared_inputs = []

    def inspect(prepared):
        prepared_inputs.append(prepared)
        if len(prepared_inputs) == 2:
            cancellation.set()

    provider = FixedProbe()
    batch = ocr.run_trials(
        payload,
        binding,
        profile(),
        rotations=(0, 90, 180),
        probe=provider,
        cancelled=cancellation,
        prepared_sink=inspect,
    )
    assert [t.status for t in batch.trials] == ["succeeded", "failed", "not_started"]
    assert batch.trials[0].raw is not None and batch.trials[0].aligned is not None
    assert batch.trials[1].error_code == "ocr_cancelled"
    assert len(provider.calls) == 1


def test_probe_external_deadline_before_worker_start(monkeypatch):
    monkeypatch.setattr(ocr.subprocess, "Popen", lambda *a, **k: pytest.fail("must not spawn"))
    with pytest.raises(ocr.OCRError, match="ocr_timeout"):
        ocr.OCRProbe().run(b"", profile(), deadline=ocr.time.monotonic() - 1)


def test_rendered_pdf_crop_bottom_origin_and_rotation():
    payload = png(Image.new("RGB", (120, 60), "white"))
    geometry = PageGeometry(
        source_width=80.0,
        source_height=60.0,
        source_frame="pdf_bottom_left_points",
        crop_box=(10.0, 20.0, 70.0, 50.0),
        rotation=0,
        bitmap_width=120,
        bitmap_height=60,
        render_dpi=150,
        source_to_canonical=page_transform(
            source_width=80.0,
            source_height=60.0,
            source_frame="pdf_bottom_left_points",
            crop_box=(10.0, 20.0, 70.0, 50.0),
            rotation=0,
        ),
        preprocessing_transforms=(),
        orientation_normalized=False,
    )
    binding = ocr.OCRInput(
        source_sha256="1" * 64,
        page_number=7,
        input_sha256=ocr.sha256(payload),
        state="rendered_bitmap",
        geometry=geometry,
    )
    prepared = ocr.prepare_ocr(payload, binding, profile(), rotation=90)
    point = apply_transform(prepared.geometry.source_to_ocr, Point(x=40.0, y=35.0))
    assert (point.x, point.y) == (30.0, 60.0)
    aligned = ocr.align_capture(prepared, fake_capture(prepared.bitmap, profile()), profile())
    assert aligned.geometry.input.page_number == 7
    assert aligned.geometry.input.source_sha256 == "1" * 64
    for region in aligned.regions:
        assert all(10 <= p.x <= 70 and 20 <= p.y <= 50 for p in region.source_polygon)


@pytest.mark.parametrize("fault", ["singular", "nonfinite", "inconsistent", "out_of_frame"])
def test_invalid_composites_and_display_extent(fault):
    payload, binding = image_input()
    prepared = ocr.prepare_ocr(payload, binding, profile(), rotation=0)
    record = prepared.geometry
    if fault in ("singular", "nonfinite"):
        invalid = AffineTransform.model_construct(
            a=0.0, b=0.0, c=0.0, d=float("nan") if fault == "nonfinite" else 0.0, e=0.0, f=0.0
        )
        record = record.model_copy(update={"source_to_ocr": invalid})
    elif fault == "inconsistent":
        record = record.model_copy(
            update={
                "ocr_to_source": inverse_transform(
                    AffineTransform(a=2.0, b=0.0, c=0.0, d=2.0, e=0.0, f=0.0)
                )
            }
        )
    else:
        outside = binding.geometry.model_copy(
            update={
                "source_to_canonical": AffineTransform(a=0.01, b=0.0, c=0.0, d=0.01, e=2.0, f=2.0)
            }
        )
        record = record.model_copy(
            update={
                "input": binding.model_copy(update={"geometry": outside}),
                "ocr_to_display": compose_transforms(
                    (record.ocr_to_source, outside.source_to_canonical)
                ),
            }
        )
    with pytest.raises(ocr.OCRError):
        ocr.align_capture(
            ocr.PreparedOCR(prepared.bitmap, record),
            fake_capture(prepared.bitmap, profile()),
            profile(),
        )


@pytest.mark.parametrize("deadline", [float("nan"), float("inf"), True])
def test_invalid_deadline(deadline):
    payload, binding = image_input()
    with pytest.raises(ocr.OCRError, match="ocr_invalid_budget"):
        ocr.run_trials(payload, binding, profile(), rotations=(0,), deadline=deadline)
    with pytest.raises(ocr.OCRError, match="ocr_invalid_budget"):
        ocr.OCRProbe().run(payload, profile(), deadline=deadline)


def test_profile_trial_allowance_and_budget_cap(monkeypatch):
    payload, binding = image_input()
    settings = profile()
    limits = settings.limits.model_copy(
        update={"orientation_trials": 1, "page_deadline_seconds": 120.0}
    )
    settings = settings.model_copy(update={"limits": limits})
    with pytest.raises(ocr.OCRError, match="ocr_invalid_trials"):
        ocr.run_trials(payload, binding, settings, rotations=(0, 90))
    clock = [100.0]
    monkeypatch.setattr(ocr.time, "monotonic", lambda: clock[0])
    provider = FixedProbe()
    batch = ocr.run_trials(
        payload, binding, settings, rotations=(0,), deadline=999.0, probe=provider
    )
    assert batch.deadline_monotonic == 160.0


def test_pre_worker_file_preparation_consumes_deadline(monkeypatch):
    clock = [100.0]
    original = ocr.tempfile.TemporaryDirectory

    def slow(*args, **kwargs):
        clock[0] += 10.0
        return original(*args, **kwargs)

    monkeypatch.setattr(ocr.time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(ocr.tempfile, "TemporaryDirectory", slow)
    monkeypatch.setattr(
        ocr.subprocess, "Popen", lambda *a, **k: pytest.fail("expired before spawn")
    )
    with pytest.raises(ocr.OCRError, match="ocr_timeout"):
        ocr.OCRProbe().run(b"", profile(), deadline=105.0)


class OwnedScriptProbe(ocr.OCRProbe):
    def __init__(self, script):
        self.script = script

    def _command(self, arguments):
        return (sys.executable, "-c", self.script, *arguments)


@pytest.mark.parametrize("fault", ["timeout", "cancel", "crash"])
def test_owned_worker_failure_reaps_and_retains_requested_trials(fault):
    payload, binding = image_input()
    cancellation = threading.Event()
    timer = threading.Timer(0.15, cancellation.set) if fault == "cancel" else None
    script = "import sys;sys.exit(4)" if fault == "crash" else "import time;time.sleep(30)"
    deadline = ocr.time.monotonic() + (0.3 if fault == "timeout" else 5.0)
    if timer:
        timer.start()
    try:
        batch = ocr.run_trials(
            payload,
            binding,
            profile(),
            rotations=(0, 90),
            deadline=deadline,
            cancelled=cancellation,
            probe=OwnedScriptProbe(script),
        )
    finally:
        if timer:
            timer.cancel()
            timer.join()
    assert batch.status == "incomplete"
    assert [t.status for t in batch.trials] == ["failed", "not_started"]
    receipt = batch.trials[0].receipt
    assert receipt is not None and receipt.reaped and receipt.returncode is not None
    assert (
        batch.trials[0].error_code
        == {"timeout": "ocr_timeout", "cancel": "ocr_cancelled", "crash": "ocr_worker_failed"}[
            fault
        ]
    )
    assert batch.elapsed_seconds < 3.0


@pytest.mark.parametrize("failed", [False, True])
def test_synthetic_audit_artifact_contract_without_provider(monkeypatch, tmp_path, failed):
    class AuditProbe(FixedProbe):
        def run(self, bitmap, settings, **kwargs):
            if failed:
                raise ocr.OCRError("ocr_provider_failed", diagnostic_type="fixed")
            raw, receipt = super().run(bitmap, settings, **kwargs)
            return fake_capture(
                bitmap, settings, ("GEOMETRY CASE 021", "TOTAL USD 246.80")
            ), receipt

    monkeypatch.setattr(ocr, "OCRProbe", AuditProbe)
    output = tmp_path / "audit"
    receipt = ocr.geometry_audit(profile(), output)
    assert receipt["status"] == ("failed" if failed else "passed")
    assert len(receipt["cases"]) == 6
    assert receipt["visual_review"] == "pending"
    assert not receipt["approval_available"]
    for path, digest in receipt["files"].items():
        assert ocr.sha256((output / path).read_bytes()) == digest
    assert (output / "READY.json").is_file()
    for case in receipt["cases"]:
        assert (output / case["case"] / "trials.json").is_file()
        assert case["visual_review"] == "pending"
    with pytest.raises(FileExistsError):
        ocr.geometry_audit(profile(), output)


@pytest.mark.real_ocr
def test_real_six_case_geometry_audit():
    config = os.environ.get("EXTRACT_OCR_PROFILE")
    output = os.environ.get("EXTRACT_OCR_GEOMETRY_OUTPUT")
    assert config and output, "Set explicit OCR profile and a new absent geometry audit directory."
    receipt = ocr.geometry_audit(load_profile(Path(config)), Path(output))
    assert receipt["status"] == "passed", receipt["cases"]
    assert len(receipt["cases"]) == 6
    assert receipt["visual_review"] == "pending"
