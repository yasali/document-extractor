"""Actual synthetic containers and pixel checks; no OCR/model or private labels."""

import io
import json
from pathlib import Path
from uuid import uuid4

import pdfplumber
import pypdfium2 as pdfium
import pytest
from PIL import Image, ImageChops
from pydantic import ValidationError
from reportlab.lib.pdfencrypt import StandardEncryption
from reportlab.pdfgen.canvas import Canvas

from extraction_workbench.adapters.pdf import (
    ObservationError,
    inspect_container,
    observe_page,
    write_native_review,
)
from extraction_workbench.config import load_profile
from extraction_workbench.evidence import apply_transform, inverse_transform

ROOT = Path(__file__).resolve().parents[2]


def limits(**changes):
    original = load_profile(ROOT / "configs/extract-rules.toml").limits
    return type(original).model_validate(original.model_dump() | changes)


def pdf(*, rotation=0, crop=False, pages=1, text="Invoice TEST 100.00", encrypt=None):
    buffer = io.BytesIO()
    canvas = Canvas(buffer, pagesize=(400, 300), invariant=1, encrypt=encrypt)
    for index in range(pages):
        canvas.setPageRotation(rotation)
        if crop:
            canvas.setCropBox((30, 40, 270, 350) if rotation in (90, 270) else (30, 40, 350, 270))
        canvas.setFont("Helvetica", 12)
        if text:
            canvas.drawString(80, 120, text)
            canvas.drawString(80, 94, f"Page {index + 1}")
        canvas.showPage()
    canvas.save()
    return buffer.getvalue()


def image(fmt="PNG", size=(120, 80), orientation=1):
    im = Image.new("RGB", size, "white")
    # Distinguishable corners verify orientation independently of the adapter's transform.
    im.paste("red", (0, 0, size[0] // 2, size[1] // 2))
    exif = im.getexif()
    exif[274] = orientation
    out = io.BytesIO()
    im.save(out, format=fmt, exif=exif)
    return out.getvalue()


def observe(data, page=1, **changes):
    return observe_page(
        data,
        page_number=page,
        attempt_id=uuid4(),
        source_artifact_id=uuid4(),
        limits=limits(**changes),
    )


@pytest.mark.parametrize(
    "data,media",
    [(pdf(), "application/pdf"), (image(), "image/png"), (image("JPEG"), "image/jpeg")],
)
def test_actual_content_and_source_identity_ignore_filenames(data, media):
    import hashlib

    info = inspect_container(data, limits())
    assert info.media_type == media
    assert info.source_sha256 == hashlib.sha256(data).hexdigest()
    assert info.byte_count == len(data) and info.page_count == 1


def test_fractional_media_edges_survive_pdfium_rounding():
    output = io.BytesIO()
    canvas = Canvas(output, pagesize=(595.28, 841.89), invariant=1)
    for number in (1, 2):
        canvas.drawString(72, 700, f"Invoice page {number}")
        canvas.showPage()
    canvas.save()

    data = output.getvalue()
    info = inspect_container(data, limits())
    assert info.page_count == 2
    assert all(page.source_width == 595.28 for page in info.pages)
    assert all(page.source_height == 841.89 for page in info.pages)
    assert "Invoice page 1" in observe(data).observation.text


@pytest.mark.parametrize(
    "data,code",
    [
        (b"not a document", "unsupported_media"),
        (b"%PDF-1.7\ninvalid", "corrupt_document"),
        (b"\x89PNG\r\n\x1a\ninvalid", "corrupt_document"),
        (b"\xff\xd8\xffinvalid", "corrupt_document"),
    ],
)
def test_bad_containers_fail_explicitly_without_private_error_text(data, code):
    with pytest.raises(ObservationError) as caught:
        inspect_container(data, limits())
    assert caught.value.code == code and str(caught.value) == code


@pytest.mark.parametrize("password", ["", "secret"])
def test_even_empty_password_encryption_is_rejected(password):
    data = pdf(encrypt=StandardEncryption(password, ownerPassword="owner"))
    with pytest.raises(ObservationError, match="encrypted_document"):
        inspect_container(data, limits())


def test_bytes_and_pages_are_inclusive_without_trimming():
    data = pdf(pages=2)
    assert inspect_container(data, limits(max_upload_bytes=len(data), max_pages=2)).page_count == 2
    with pytest.raises(ObservationError) as caught:
        inspect_container(data + b" ", limits(max_upload_bytes=len(data)))
    assert caught.value.code == "upload_too_large"
    assert caught.value.configured_limit == len(data)
    assert caught.value.observed_value == len(data) + 1
    with pytest.raises(ObservationError, match="page_limit_exceeded"):
        inspect_container(data, limits(max_pages=1))
    assert inspect_container(pdf(pages=10), limits()).page_count == 10
    with pytest.raises(ObservationError, match="page_limit_exceeded"):
        inspect_container(pdf(pages=11), limits())


def test_image_pixel_boundaries_reject_before_decode(monkeypatch):
    data = image(size=(100, 80))
    assert inspect_container(data, limits(max_page_pixels=8000, max_pixel_side=100)).page_count == 1
    called = []
    monkeypatch.setattr(Image.Image, "load", lambda self, *a, **k: called.append(True))
    with pytest.raises(ObservationError, match="pixel_limit_exceeded"):
        inspect_container(data, limits(max_page_pixels=7999))
    with pytest.raises(ObservationError, match="pixel_limit_exceeded"):
        inspect_container(data, limits(max_pixel_side=99))
    assert not called


def test_pdf_dimension_preflight_rejects_before_render(monkeypatch):
    data = pdf()
    info = inspect_container(data, limits())
    geometry = info.pages[0]
    assert (geometry.bitmap_width, geometry.bitmap_height) == (1112, 834)
    area = geometry.bitmap_width * geometry.bitmap_height
    assert observe(data, max_page_pixels=area).observation.geometry.bitmap_width == 1112
    called = []
    monkeypatch.setattr(pdfium.PdfPage, "render", lambda *a, **k: called.append(True))
    with pytest.raises(ObservationError, match="pixel_limit_exceeded"):
        observe(data, max_page_pixels=area - 1)
    assert not called


@pytest.mark.parametrize("rotation", [0, 90, 180, 270])
@pytest.mark.parametrize("cropped", [False, True])
def test_all_cardinal_crop_transforms_enclose_actual_rendered_glyphs(rotation, cropped):
    result = observe(pdf(rotation=rotation, crop=cropped))
    obs = result.observation
    assert obs.state == "observing"  # Acquisition awaiting explicit routing, not a finished page.
    assert obs.method == "native" and obs.page_number == 1
    assert "Invoice" in obs.text and "100.00" in obs.text
    assert len(result.capture.characters) > 10 and result.capture.words
    assert obs.geometry.rotation == rotation and obs.geometry.render_dpi == 200
    im = Image.open(io.BytesIO(result.preview_png)).convert("RGB")
    assert im.size == (obs.geometry.bitmap_width, obs.geometry.bitmap_height)
    dark = ImageChops.difference(im, Image.new("RGB", im.size, "white")).convert("L")
    covered = Image.new("L", im.size, 0)
    from PIL import ImageDraw

    drawing = ImageDraw.Draw(covered)
    for region in obs.regions:
        box = region.canonical_bbox
        rect = (
            int(box.x0 * im.width) - 2,
            int(box.y0 * im.height) - 2,
            int(box.x1 * im.width) + 2,
            int(box.y1 * im.height) + 2,
        )
        assert dark.crop(rect).getbbox() is not None
        drawing.rectangle(rect, fill=255)
        inverse = inverse_transform(obs.geometry.source_to_canonical)
        for point in region.raw_polygon:
            mapped = apply_transform(obs.geometry.source_to_canonical, point)
            restored = apply_transform(inverse, mapped)
            assert restored.x == pytest.approx(point.x) and restored.y == pytest.approx(point.y)
    # Every rendered dark glyph pixel is enclosed, not just a plausible box on the right page.
    assert ImageChops.subtract(dark, covered).getbbox() is None
    for token in obs.tokens:
        region = next(r for r in obs.regions if r.region_id == token.region_id)
        assert region.text[token.raw_span.start : token.raw_span.end] == token.text


def test_sparse_broken_text_and_image_only_pages_are_retained_for_routing():
    sparse = observe(pdf(text="A"))
    assert sparse.observation.routing_signals.nonspace_characters < 20
    broken = observe(pdf(text="(cid:123)"))
    assert "corrupt" in broken.observation.routing_signals.reason
    blank = observe(pdf(text=""))
    assert blank.observation.text == "" and blank.observation.regions == ()
    assert blank.observation.state == "observing" and blank.preview_png
    assert blank.observation.routing_signals.reason == "no_native_text"


@pytest.mark.parametrize("fmt", ["PNG", "JPEG"])
@pytest.mark.parametrize("orientation", list(range(1, 9)))
def test_images_preserve_pixels_and_record_exif_orientation_without_fake_text(fmt, orientation):
    result = observe(image(fmt, orientation=orientation))
    obs = result.observation
    assert obs.text == "" and obs.tokens == () and obs.state == "observing"
    assert result.capture.exif_orientation == orientation
    im = Image.open(io.BytesIO(result.preview_png)).convert("RGB")
    assert im.size == ((80, 120) if orientation >= 5 else (120, 80))
    from extraction_workbench.contracts import Point

    mapped = apply_transform(obs.geometry.source_to_canonical, Point(x=20.0, y=20.0))
    red = im.getpixel((int(mapped.x * im.width), int(mapped.y * im.height)))
    assert red[0] > 200 and red[1] < 50 and red[2] < 50


@pytest.mark.parametrize(
    "name,maximum", [("max_page_characters", 5), ("max_page_regions", 1), ("max_page_tokens", 1)]
)
def test_native_collection_excess_fails_without_truncation(name, maximum):
    with pytest.raises(ObservationError) as caught:
        observe(pdf(), **{name: maximum})
    assert caught.value.code == "observation_limit_exceeded"
    assert caught.value.limit_name == name
    assert caught.value.observed_value > caught.value.configured_limit


def test_renderer_output_is_rechecked(monkeypatch):
    original = pdfium.PdfPage.render

    def wrong_size(*a, **k):
        bitmap = original(*a, **k)
        monkeypatch.setattr(bitmap, "to_pil", lambda: Image.new("RGB", (100, 100), "white"))
        return bitmap

    monkeypatch.setattr(pdfium.PdfPage, "render", wrong_size)
    with pytest.raises(ObservationError, match="invalid_geometry"):
        observe(pdf())


def test_invalid_page_and_validation_bypass_do_not_start_observation():
    with pytest.raises(ObservationError, match="invalid_page"):
        observe(pdf(), page=0)
    with pytest.raises(ObservationError, match="invalid_page"):
        observe(pdf(), page=2)
    invalid = limits().model_copy(update={"max_page_pixels": 0})
    with pytest.raises(ValidationError):
        inspect_container(pdf(), invalid)


def test_native_overlay_audit(tmp_path):
    """Learner can rerun this named test into a fresh var/ basetemp for the ten-overlay gate."""
    sources = tuple(pdf(rotation=r, crop=c) for c in (False, True) for r in (0, 90, 180, 270)) + (
        pdf(pages=2),
    )
    output = tmp_path / "native-review"
    review = write_native_review(sources, output=output, limits=limits())
    manifest = json.loads((output / "manifest.json").read_text())
    assert review == output / "index.html" and review.is_file()
    assert len(manifest["pages"]) == 10
    assert {page["rotation"] for page in manifest["pages"]} == {0, 90, 180, 270}
    for page in manifest["pages"]:
        observation = json.loads((output / page["observation"]).read_text())
        assert observation["page_number"] == page["page_number"]
        assert observation["geometry"]["rotation"] == page["rotation"]
        assert (output / page["overlay"]).is_file()
        assert observation["state"] == "observing"
    with pytest.raises(ObservationError, match="review_output_exists"):
        write_native_review(sources, output=output, limits=limits())


def test_inclusive_text_region_and_token_limits_keep_every_word():
    data = pdf()
    initial = observe(data)
    text_count = max(
        len(initial.capture.characters),
        len(initial.capture.raw_text),
        len(initial.observation.text),
    )
    count = len(initial.capture.words)
    result = observe(
        data, max_page_characters=text_count, max_page_regions=count, max_page_tokens=count
    )
    assert len(result.capture.words) == count
    assert result.observation.text == initial.observation.text


@pytest.mark.parametrize("origin", [(10, 20), (-50, -40)])
@pytest.mark.parametrize("rotation", [0, 90, 180, 270])
def test_nonzero_and_negative_media_origins_are_recorded_and_aligned(origin, rotation):
    with pdfium.PdfDocument(pdf(rotation=rotation)) as doc:
        page = doc[0]
        try:
            x, y = origin
            page.set_mediabox(x, y, x + 400, y + 300)
            page.set_cropbox(30, 40, 350, 270)
        finally:
            page.close()
        out = io.BytesIO()
        doc.save(out)
    result = observe(out.getvalue())
    assert result.capture.original_media_box[:2] == origin
    im = Image.open(io.BytesIO(result.preview_png)).convert("RGB")
    dark = ImageChops.difference(im, Image.new("RGB", im.size, "white")).convert("L")
    from PIL import ImageDraw

    cover = Image.new("L", im.size, 0)
    drawing = ImageDraw.Draw(cover)
    for region in result.observation.regions:
        box = region.canonical_bbox
        rect = (
            int(box.x0 * im.width) - 2,
            int(box.y0 * im.height) - 2,
            int(box.x1 * im.width) + 2,
            int(box.y1 * im.height) + 2,
        )
        assert dark.crop(rect).getbbox() is not None
        drawing.rectangle(rect, fill=255)
    assert result.observation.regions and ImageChops.subtract(dark, cover).getbbox() is None


def test_outside_and_partial_crop_text_is_retained_without_clipping_boxes():
    buffer = io.BytesIO()
    canvas = Canvas(buffer, pagesize=(400, 300), invariant=1)
    canvas.setCropBox((50, 40, 350, 270))
    canvas.drawString(80, 120, "Visible invoice")
    canvas.drawString(1, 100, "Out")
    canvas.drawString(40, 80, "Partial")
    canvas.drawString(-40, 60, "Invalid")
    canvas.showPage()
    canvas.save()
    result = observe(buffer.getvalue())
    visibility = {w.text: w.visibility for w in result.capture.words}
    assert visibility["Out"] == "outside_crop"
    assert visibility["Partial"] == "partial_crop"
    assert visibility["Invalid"] == "invalid"
    assert all(s in result.capture.raw_text for s in ("Out", "Partial", "Invalid"))
    assert result.observation.text == "Visible invoice"
    assert result.observation.routing_signals.invalid_boxes == 2


def test_nonfinite_native_geometry_fails_with_a_safe_diagnostic(monkeypatch):
    getter = pdfplumber.page.Page.chars.fget

    def invalid_chars(page):
        chars = getter(page)
        return [chars[0] | {"x0": float("nan")}, *chars[1:]]

    monkeypatch.setattr(pdfplumber.page.Page, "chars", property(invalid_chars))
    with pytest.raises(ObservationError, match="invalid_geometry"):
        observe(pdf())


def test_truncated_compressed_image_and_unsupported_formats_are_rejected():
    with pytest.raises(ObservationError, match="corrupt_document"):
        inspect_container(image("JPEG")[:-100], limits())
    out = io.BytesIO()
    Image.new("RGB", (20, 20)).save(out, format="GIF")
    with pytest.raises(ObservationError, match="unsupported_media"):
        inspect_container(out.getvalue(), limits())


def test_mixed_pdf_preserves_native_and_raster_page_acquisition():
    from reportlab.lib.utils import ImageReader

    out = io.BytesIO()
    canvas = Canvas(out, pagesize=(400, 300), invariant=1)
    canvas.drawString(80, 120, "Invoice native page")
    canvas.showPage()
    canvas.drawImage(ImageReader(io.BytesIO(image())), 40, 40, 240, 160)
    canvas.showPage()
    canvas.save()
    data = out.getvalue()
    assert inspect_container(data, limits()).page_count == 2
    assert observe(data, page=1).observation.text == "Invoice native page"
    scanned = observe(data, page=2)
    assert scanned.observation.text == "" and scanned.observation.tokens == ()
    pixel = Image.open(io.BytesIO(scanned.preview_png)).convert("RGB").getpixel((150, 330))
    assert pixel[0] > 200 and pixel[1] < 50 and pixel[2] < 50


def test_form_appearance_is_rendered_without_document_action_calls(monkeypatch):
    buffer = io.BytesIO()
    canvas = Canvas(buffer, pagesize=(400, 300), invariant=1)
    canvas.acroForm.textfield(
        name="amount",
        value="120.00",
        x=80,
        y=100,
        width=150,
        height=30,
        borderWidth=0,
        fillColor=None,
    )
    canvas.showPage()
    canvas.save()

    def forbidden(*args, **kwargs):
        raise AssertionError("Document action execution is forbidden")

    for name in ("do_document_js_actions", "do_document_open_action", "do_document_aaction"):
        if hasattr(pdfium.PdfDocument, name):
            monkeypatch.setattr(pdfium.PdfDocument, name, forbidden)
    result = observe(buffer.getvalue())
    im = Image.open(io.BytesIO(result.preview_png)).convert("RGB")
    area = im.crop((220, 465, 640, 560))
    assert area.convert("L").point(lambda value: 255 if value < 80 else 0).getbbox() is not None


def test_review_html_escapes_document_text_and_binds_artifact_bytes(tmp_path):
    import hashlib

    output = tmp_path / "escaped-review"
    path = write_native_review(
        (pdf(text="<script>bad()</script>"),), output=output, limits=limits()
    )
    assert "<script>" not in path.read_text() and "&lt;script&gt;" in path.read_text()
    manifest = json.loads((output / "manifest.json").read_text())
    for artifact in manifest["artifacts"]:
        data = (output / artifact["path"]).read_bytes()
        assert len(data) == artifact["byte_count"]
        assert hashlib.sha256(data).hexdigest() == artifact["sha256"]
    assert (output / "READY").read_text() == hashlib.sha256(
        (output / "manifest.json").read_bytes()
    ).hexdigest()
    assert output.stat().st_mode & 0o777 == 0o700
    assert all(p.stat().st_mode & 0o777 == 0o600 for p in output.iterdir())


def test_transparent_image_rgb_is_composited_without_exposing_invisible_pixels():
    out = io.BytesIO()
    rgba = Image.new("RGBA", (50, 40), (0, 0, 0, 0))
    rgba.putpixel((5, 5), (200, 0, 0, 128))
    rgba.save(out, format="PNG")
    preview = Image.open(io.BytesIO(observe(out.getvalue()).preview_png)).convert("RGB")
    assert preview.getpixel((20, 20)) == (255, 255, 255)
    assert preview.getpixel((5, 5)) == (227, 127, 127)


def test_fractional_crop_uses_actual_renderer_preflight_dimensions():
    with pdfium.PdfDocument(pdf()) as doc:
        page = doc[0]
        try:
            page.set_cropbox(30.12345, 40.12345, 390.12345, 256.12345)
        finally:
            page.close()
        out = io.BytesIO()
        doc.save(out)
    result = observe(out.getvalue())
    assert Image.open(io.BytesIO(result.preview_png)).size == (
        result.observation.geometry.bitmap_width,
        result.observation.geometry.bitmap_height,
    )


@pytest.mark.parametrize("mode", ["RGB", "RGBA", "P"])
def test_plain_png_without_exif_is_not_rejected_after_metadata_inspection(mode):
    out = io.BytesIO()
    Image.new(mode, (40, 30)).save(out, format="PNG")
    assert inspect_container(out.getvalue(), limits()).media_type == "image/png"
    assert Image.open(io.BytesIO(observe(out.getvalue()).preview_png)).size == (40, 30)
