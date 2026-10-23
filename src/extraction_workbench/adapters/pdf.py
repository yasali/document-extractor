"""Bounded native acquisition, awaiting routing and T016 terminable worker integration.

PDF source coordinates are unrotated MediaBox-local bottom-left points. pdfplumber's
already-rotated coordinates are inverted before applying the cropped display transform.
Raw acquisition remains state=observing, including empty and suspect text. No OCR, business
classification or completed-extraction verdict is supplied here.
"""

import hashlib
import html
import io
import json
import math
import os
from collections.abc import Iterable
from dataclasses import dataclass
from importlib.metadata import version
from pathlib import Path
from typing import Any, Literal
from uuid import UUID, uuid4

import pdfplumber
import pypdfium2 as pdfium  # type: ignore[import-untyped]
import pypdfium2.raw as pdfium_raw  # type: ignore[import-untyped]
from PIL import Image, ImageDraw, ImageOps

from extraction_workbench.config import ResourceLimits, canonical_sha256
from extraction_workbench.contracts import (
    AffineTransform,
    FiniteNumber,
    PageGeometry,
    PageObservation,
    Point,
    RawSpan,
    RoutingSignals,
    Sha256,
    SourceRegion,
    StrictRecord,
    TextToken,
    VersionIdentity,
)
from extraction_workbench.evidence import (
    apply_transform,
    canonical_box,
    compose_transforms,
    inverse_transform,
    page_transform,
)

Box = tuple[FiniteNumber, FiniteNumber, FiniteNumber, FiniteNumber]
MediaType = Literal["application/pdf", "image/png", "image/jpeg"]


class ObservationError(ValueError):
    """Safe diagnostic, without source bytes, private text or library traceback."""

    def __init__(
        self,
        code: str,
        *,
        limit_name: str | None = None,
        configured_limit: int | None = None,
        observed_value: int | None = None,
    ) -> None:
        self.code = code
        self.limit_name = limit_name
        self.configured_limit = configured_limit
        self.observed_value = observed_value
        super().__init__(code)


class ContainerInfo(StrictRecord):
    source_sha256: Sha256
    byte_count: int
    media_type: MediaType
    page_count: int
    pages: tuple[PageGeometry, ...]
    original_media_boxes: tuple[Box | None, ...]
    original_crop_boxes: tuple[Box | None, ...]
    exif_orientation: int


class NativeCharacter(StrictRecord):
    text: str
    parser_bbox: Box
    raw_polygon: tuple[Point, ...]


class NativeWord(StrictRecord):
    text: str
    character_indices: tuple[int, ...]
    raw_polygon: tuple[Point, ...]
    visibility: Literal["visible", "outside_crop", "partial_crop", "invalid"]


class NativeCapture(StrictRecord):
    observation_id: UUID
    source_sha256: Sha256
    original_media_box: Box | None
    original_crop_box: Box | None
    exif_orientation: int
    raw_text: str
    characters: tuple[NativeCharacter, ...]
    words: tuple[NativeWord, ...]
    versions: tuple[VersionIdentity, ...]


@dataclass(frozen=True)
class NativePage:
    observation: PageObservation
    capture: NativeCapture
    preview_png: bytes


def _box(values: Iterable[float]) -> Box:
    x0, y0, x1, y1 = values
    if not all(math.isfinite(v) for v in (x0, y0, x1, y1)):
        raise ObservationError("invalid_geometry")
    return x0, y0, x1, y1


def _limit(name: str, observed: int, configured: int, code: str) -> None:
    if observed > configured:
        raise ObservationError(
            code, limit_name=name, configured_limit=configured, observed_value=observed
        )


def _pixels(width: int, height: int, limits: ResourceLimits) -> None:
    if width <= 0 or height <= 0:
        raise ObservationError("invalid_geometry")
    _limit("max_pixel_side", max(width, height), limits.max_pixel_side, "pixel_limit_exceeded")
    _limit("max_page_pixels", width * height, limits.max_page_pixels, "pixel_limit_exceeded")


def _png(image: Image.Image) -> bytes:
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def _rgb_white(image: Image.Image) -> Image.Image:
    # Discarding alpha can expose hidden RGB content; composite onto the page background.
    if image.mode in ("RGBA", "LA") or "transparency" in image.info:
        with image.convert("RGBA") as rgba:
            result = Image.new("RGB", image.size, "white")
            result.paste(rgba, mask=rgba.getchannel("A"))
            return result
    return image.convert("RGB")


def _image_geometry(image: Image.Image, limits: ResourceLimits) -> tuple[PageGeometry, int]:
    width, height = image.size
    _pixels(width, height, limits)
    orientation = image.getexif().get(274, 1)
    if type(orientation) is not int or orientation not in range(1, 9):
        raise ObservationError("invalid_geometry")
    transforms = {
        1: (1, 0, 0, 1, 0, 0),
        2: (-1, 0, 0, 1, 1, 0),
        3: (-1, 0, 0, -1, 1, 1),
        4: (1, 0, 0, -1, 0, 1),
        5: (0, 1, 1, 0, 0, 0),
        6: (0, 1, -1, 0, 1, 0),
        7: (0, -1, -1, 0, 1, 1),
        8: (0, -1, 1, 0, 0, 1),
    }
    orient = AffineTransform(
        **dict(zip("abcdef", map(float, transforms[orientation]), strict=True))
    )
    base = page_transform(
        source_width=float(width),
        source_height=float(height),
        source_frame="image_top_left_pixels",
        crop_box=None,
        rotation=0,
    )
    bitmap = (height, width) if orientation >= 5 else (width, height)
    _pixels(*bitmap, limits)
    return PageGeometry(
        source_width=float(width),
        source_height=float(height),
        source_frame="image_top_left_pixels",
        crop_box=None,
        rotation={3: 180, 6: 90, 8: 270}.get(orientation, 0),
        bitmap_width=bitmap[0],
        bitmap_height=bitmap[1],
        render_dpi=limits.render_dpi,
        source_to_canonical=compose_transforms((base, orient)),
        preprocessing_transforms=(orient,) if orientation != 1 else (),
        orientation_normalized=orientation != 1,
    ), orientation


def _reconcile_pdf_crop(crop: Box, source_width: float, source_height: float) -> Box:
    """Snap only PDFium's near-boundary float rounding to the parsed MediaBox."""
    x0, y0, x1, y1 = crop
    tolerance = {"rel_tol": 1e-7, "abs_tol": 1e-5}
    if x0 < 0 and math.isclose(x0, 0, **tolerance):
        x0 = 0.0
    if y0 < 0 and math.isclose(y0, 0, **tolerance):
        y0 = 0.0
    if x1 > source_width and math.isclose(x1, source_width, **tolerance):
        x1 = source_width
    if y1 > source_height and math.isclose(y1, source_height, **tolerance):
        y1 = source_height
    return x0, y0, x1, y1


def _pdf_info(
    data: bytes, limits: ResourceLimits
) -> tuple[tuple[PageGeometry, ...], tuple[Box, ...], tuple[Box, ...]]:
    try:
        document = pdfium.PdfDocument(data)
    except pdfium.PdfiumError as error:
        code = (
            "encrypted_document"
            if error.err_code == pdfium_raw.FPDF_ERR_PASSWORD
            else "corrupt_document"
        )
        raise ObservationError(code) from None
    with document:
        if pdfium_raw.FPDF_GetSecurityHandlerRevision(document) != -1:
            raise ObservationError("encrypted_document")
        if document.get_formtype() in (
            pdfium_raw.FORMTYPE_XFA_FULL,
            pdfium_raw.FORMTYPE_XFA_FOREGROUND,
        ):
            raise ObservationError("unsupported_media")
        count = len(document)
        _limit("max_pages", count, limits.max_pages, "page_limit_exceeded")
        if not count:
            raise ObservationError("corrupt_document")
        geometries, media_boxes, crop_boxes = [], [], []
        with pdfplumber.open(io.BytesIO(data)) as parsed:
            if parsed.doc.encryption:
                raise ObservationError("encrypted_document")
            if len(parsed.pages) != count:
                raise ObservationError("corrupt_document")
            for index, native in enumerate(parsed.pages):
                if (
                    native.rotation not in (0, 90, 180, 270)
                    or native.page_obj.attrs.get("UserUnit", 1) != 1
                ):
                    raise ObservationError("invalid_geometry")
                media = _box(float(x) for x in native.page_obj.mediabox)
                original_crop = _box(float(x) for x in native.page_obj.cropbox)
                if (
                    len(media) != 4
                    or len(original_crop) != 4
                    or not all(math.isfinite(x) for x in (*media, *original_crop))
                ):
                    raise ObservationError("invalid_geometry")
                mx, my, right, top = media
                width, height = right - mx, top - my
                page = document[index]
                try:
                    crop = _box(
                        float(v - origin)
                        for v, origin in zip(page.get_bbox(), (mx, my, mx, my), strict=True)
                    )
                    crop = _reconcile_pdf_crop(crop, width, height)
                    rotation = page.get_rotation()
                    if rotation != native.rotation:
                        raise ObservationError("invalid_geometry")
                    transform = page_transform(
                        source_width=width,
                        source_height=height,
                        source_frame="pdf_bottom_left_points",
                        crop_box=crop,
                        rotation=rotation,
                    )
                    view_width, view_height = crop[2] - crop[0], crop[3] - crop[1]
                    if rotation in (90, 270):
                        view_width, view_height = view_height, view_width
                    if not all(
                        math.isclose(a, b, rel_tol=1e-6, abs_tol=1e-5)
                        for a, b in zip(page.get_size(), (view_width, view_height), strict=True)
                    ):
                        raise ObservationError("invalid_geometry")
                    bitmap_width = math.ceil(view_width * limits.render_dpi / 72)
                    bitmap_height = math.ceil(view_height * limits.render_dpi / 72)
                    _pixels(bitmap_width, bitmap_height, limits)
                    geometries.append(
                        PageGeometry(
                            source_width=width,
                            source_height=height,
                            source_frame="pdf_bottom_left_points",
                            crop_box=crop,
                            rotation=rotation,
                            bitmap_width=bitmap_width,
                            bitmap_height=bitmap_height,
                            render_dpi=limits.render_dpi,
                            source_to_canonical=transform,
                            preprocessing_transforms=(),
                            orientation_normalized=rotation != 0,
                        )
                    )
                    media_boxes.append(media)
                    crop_boxes.append(original_crop)
                finally:
                    page.close()
        return tuple(geometries), tuple(media_boxes), tuple(crop_boxes)


def inspect_container(data: bytes, limits: ResourceLimits) -> ContainerInfo:
    """Trusted byte snapshot; stream limits before constructing it belong to ingestion T013."""
    limits = ResourceLimits.model_validate(limits)
    if type(data) is not bytes:
        raise ObservationError("invalid_source")
    _limit("max_upload_bytes", len(data), limits.max_upload_bytes, "upload_too_large")
    media: tuple[Box | None, ...]
    crops: tuple[Box | None, ...]
    try:
        if data.startswith(b"%PDF-"):
            pages, media, crops = _pdf_info(data, limits)
            kind: MediaType = "application/pdf"
            orientation = 1
        elif data.startswith((b"\x89PNG\r\n\x1a\n", b"\xff\xd8\xff")):
            with Image.open(io.BytesIO(data)) as image:
                if image.format not in ("PNG", "JPEG") or getattr(image, "n_frames", 1) != 1:
                    raise ObservationError("unsupported_media")
                geometry, orientation = _image_geometry(image, limits)
                kind = "image/png" if image.format == "PNG" else "image/jpeg"
            # PNG getexif() may load pixels. Verify on a fresh decoder so its file is intact.
            with Image.open(io.BytesIO(data)) as verifier:
                verifier.verify()
            # Verify the actual compressed pixel stream too, after header dimension preflight.
            with Image.open(io.BytesIO(data)) as image:
                image.load()
                _pixels(image.width, image.height, limits)
                if image.size != (int(geometry.source_width), int(geometry.source_height)):
                    raise ObservationError("invalid_geometry")
            pages, media, crops = (geometry,), (None,), (None,)
        else:
            raise ObservationError("unsupported_media")
        return ContainerInfo(
            source_sha256=hashlib.sha256(data).hexdigest(),
            byte_count=len(data),
            media_type=kind,
            page_count=len(pages),
            pages=pages,
            original_media_boxes=media,
            original_crop_boxes=crops,
            exif_orientation=orientation,
        )
    except ObservationError:
        raise
    except Image.DecompressionBombError:
        raise ObservationError(
            "pixel_limit_exceeded",
            limit_name="max_page_pixels",
            configured_limit=limits.max_page_pixels,
        ) from None
    except Exception:
        raise ObservationError("corrupt_document") from None


def _polygon(box: Box) -> tuple[Point, ...]:
    x0, y0, x1, y1 = box
    return (Point(x=x0, y=y0), Point(x=x1, y=y0), Point(x=x1, y=y1), Point(x=x0, y=y1))


def _native(
    data: bytes, index: int, geometry: PageGeometry, limits: ResourceLimits, observation_id: UUID
) -> tuple[
    tuple[NativeCharacter, ...],
    tuple[NativeWord, ...],
    tuple[SourceRegion, ...],
    tuple[TextToken, ...],
    int,
]:
    with pdfplumber.open(io.BytesIO(data)) as document:
        page = document.pages[index]
        chars = page.chars
        _limit(
            "max_page_characters",
            max(len(chars), sum(len(c["text"]) for c in chars)),
            limits.max_page_characters,
            "observation_limit_exceeded",
        )
        # pdfminer/pdfplumber already applied /Rotate; invert that MediaBox display map.
        full = page_transform(
            source_width=geometry.source_width,
            source_height=geometry.source_height,
            source_frame="pdf_bottom_left_points",
            crop_box=None,
            rotation=geometry.rotation,
        )
        reverse = inverse_transform(full)
        bx, by = page.mediabox[:2]

        def raw_polygon(obj: dict[str, Any]) -> tuple[Point, ...]:
            parser_box = (
                float(obj["x0"]),
                float(obj["top"]),
                float(obj["x1"]),
                float(obj["bottom"]),
            )
            points = _polygon(parser_box)
            return tuple(
                apply_transform(
                    reverse, Point(x=(p.x - bx) / page.width, y=(p.y - by) / page.height)
                )
                for p in points
            )

        characters = tuple(
            NativeCharacter(
                text=c["text"],
                parser_bbox=_box(float(c[k]) for k in ("x0", "top", "x1", "bottom")),
                raw_polygon=raw_polygon(c),
            )
            for c in chars
        )
        char_ids = {id(c): i for i, c in enumerate(chars)}
        directions = {
            0: ("ttb", "ltr", "ltr", "btt"),
            90: ("rtl", "ttb", "rtl", "ttb"),
            180: ("btt", "rtl", "rtl", "ttb"),
            270: ("ltr", "btt", "ltr", "btt"),
        }
        line_dir, char_dir, rotated_line, rotated_char = directions[geometry.rotation]
        extracted = page.extract_words(
            return_chars=True,
            use_text_flow=True,
            expand_ligatures=False,
            line_dir=line_dir,
            char_dir=char_dir,
            line_dir_rotated=rotated_line,
            char_dir_rotated=rotated_char,
        )
        _limit(
            "max_page_regions",
            len(extracted),
            limits.max_page_regions,
            "observation_limit_exceeded",
        )
        _limit(
            "max_page_tokens", len(extracted), limits.max_page_tokens, "observation_limit_exceeded"
        )
        words, regions, tokens = [], [], []
        invalid = 0
        x0, y0, x1, y1 = geometry.crop_box or (
            0.0,
            0.0,
            geometry.source_width,
            geometry.source_height,
        )
        for index, word in enumerate(extracted):
            polygon = raw_polygon(word)
            xs, ys = [p.x for p in polygon], [p.y for p in polygon]
            visibility: Literal["visible", "outside_crop", "partial_crop", "invalid"] = "visible"
            if (
                min(xs) < 0
                or max(xs) > geometry.source_width
                or min(ys) < 0
                or max(ys) > geometry.source_height
            ):
                visibility = "invalid"
                invalid += 1
            elif max(xs) <= x0 or min(xs) >= x1 or max(ys) <= y0 or min(ys) >= y1:
                visibility = "outside_crop"
            elif min(xs) < x0 or max(xs) > x1 or min(ys) < y0 or max(ys) > y1:
                visibility = "partial_crop"
                invalid += 1
            elif min(xs) == max(xs) or min(ys) == max(ys):
                visibility = "invalid"
                invalid += 1
            words.append(
                NativeWord(
                    text=word["text"],
                    raw_polygon=polygon,
                    character_indices=tuple(char_ids[id(c)] for c in word["chars"]),
                    visibility=visibility,
                )
            )
            if visibility == "visible":
                region_id = uuid4()
                regions.append(
                    SourceRegion(
                        region_id=region_id,
                        observation_id=observation_id,
                        raw_polygon=polygon,
                        canonical_bbox=canonical_box(polygon, geometry),
                        text=word["text"],
                        recognition_score=None,
                    )
                )
                tokens.append(
                    TextToken(
                        token_id=uuid4(),
                        region_id=region_id,
                        source_order=index,
                        text=word["text"],
                        raw_span=RawSpan(start=0, end=len(word["text"])),
                    )
                )
        return characters, tuple(words), tuple(regions), tuple(tokens), invalid


def observe_page(
    data: bytes,
    *,
    page_number: int,
    attempt_id: UUID,
    source_artifact_id: UUID,
    limits: ResourceLimits,
) -> NativePage:
    limits = ResourceLimits.model_validate(limits)
    info = inspect_container(data, limits)
    if type(page_number) is not int or not 1 <= page_number <= info.page_count:
        raise ObservationError("invalid_page")
    if not isinstance(attempt_id, UUID) or not isinstance(source_artifact_id, UUID):
        raise ObservationError("invalid_identity")
    geometry = info.pages[page_number - 1]
    observation_id = uuid4()
    try:
        if info.media_type == "application/pdf":
            characters, words, regions, tokens, invalid = _native(
                data, page_number - 1, geometry, limits, observation_id
            )
            with pdfium.PdfDocument(data) as document:
                if document.get_formtype() in (
                    pdfium_raw.FORMTYPE_XFA_FULL,
                    pdfium_raw.FORMTYPE_XFA_FOREGROUND,
                ):
                    raise ObservationError("unsupported_media")
                # No JS platform, XFA or document action callbacks are enabled.
                document.init_forms(
                    config=pdfium_raw.FPDF_FORMFILLINFO(version=2, xfa_disabled=True)
                )
                page = document[page_number - 1]
                try:
                    _pixels(
                        math.ceil(page.get_width() * limits.render_dpi / 72),
                        math.ceil(page.get_height() * limits.render_dpi / 72),
                        limits,
                    )
                    bitmap = page.render(
                        scale=limits.render_dpi / 72, draw_annots=True, may_draw_forms=True
                    )
                    try:
                        image = bitmap.to_pil().convert("RGB")
                    finally:
                        bitmap.close()
                finally:
                    page.close()
        else:
            characters, words, regions, tokens, invalid = (), (), (), (), 0
            with Image.open(io.BytesIO(data)) as source:
                _pixels(source.width, source.height, limits)
                with ImageOps.exif_transpose(source) as oriented:
                    image = _rgb_white(oriented)
        _pixels(image.width, image.height, limits)
        if image.size != (geometry.bitmap_width, geometry.bitmap_height):
            raise ObservationError("invalid_geometry")
        text = " ".join(r.text or "" for r in regions)
        _limit(
            "max_page_characters",
            len(text),
            limits.max_page_characters,
            "observation_limit_exceeded",
        )
        raw_text = "".join(c.text for c in characters)
        nonspace = [c for c in text if not c.isspace()]
        corrupt = (
            "\ufffd" in raw_text
            or "(cid:" in raw_text
            or any(not c.isprintable() and not c.isspace() for c in raw_text)
        )
        reason = "native_acquired_pending_routing" if text else "no_native_text"
        if corrupt:
            reason = "corrupt_native_text_pending_routing"
        if invalid:
            reason = "invalid_native_boxes_pending_routing"
        observation = PageObservation(
            observation_id=observation_id,
            attempt_id=attempt_id,
            page_number=page_number,
            state="observing",
            method="native",
            geometry=geometry,
            text=text,
            routing_signals=RoutingSignals(
                nonspace_characters=len(nonspace),
                word_count=len(tokens),
                printable_ratio=sum(c.isprintable() for c in nonspace) / len(nonspace)
                if nonspace
                else 0.0,
                invalid_boxes=invalid,
                reason=reason,
            ),
            regions=regions,
            tokens=tokens,
            source_artifact_ids=(source_artifact_id,),
            error=None,
        )
        capture = NativeCapture(
            observation_id=observation_id,
            source_sha256=info.source_sha256,
            original_media_box=info.original_media_boxes[page_number - 1],
            original_crop_box=info.original_crop_boxes[page_number - 1],
            exif_orientation=info.exif_orientation,
            raw_text=raw_text,
            characters=characters,
            words=words,
            versions=tuple(
                VersionIdentity(component=p, version=version(p), content_sha256=None)
                for p in ("pdfplumber", "pdfminer.six", "pypdfium2", "pillow")
            )
            + (
                VersionIdentity(
                    component="pdfium", version=str(pdfium.PDFIUM_INFO), content_sha256=None
                ),
            ),
        )
        return NativePage(observation=observation, capture=capture, preview_png=_png(image))
    except ObservationError:
        raise
    except (ValueError, ArithmeticError):
        raise ObservationError("invalid_geometry") from None
    except Exception:
        raise ObservationError("corrupt_document") from None


def _write(path: Path, data: bytes) -> None:
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(descriptor, "wb") as stream:
        stream.write(data)


def write_native_review(
    sources: tuple[bytes, ...], *, output: Path, limits: ResourceLimits
) -> Path:
    """Create a fresh private audit pack for operator/tests; no application serve CLI."""
    limits = ResourceLimits.model_validate(limits)
    if not output.is_absolute() or ".." in output.parts:
        raise ObservationError("invalid_review_output")
    try:
        output.mkdir(mode=0o700)
    except FileExistsError:
        raise ObservationError("review_output_exists") from None
    records, articles = [], []
    artifacts: list[dict[str, Any]] = []

    def store(name: str, data: bytes) -> None:
        _write(output / name, data)
        artifacts.append(
            dict(path=name, byte_count=len(data), sha256=hashlib.sha256(data).hexdigest())
        )

    attempt_id = uuid4()
    for data in sources:
        info = inspect_container(data, limits)
        if info.media_type != "application/pdf":
            raise ObservationError("unsupported_media")
        source_id = uuid4()
        source_name = f"{source_id}.pdf"
        store(source_name, data)
        for number in range(1, info.page_count + 1):
            result = observe_page(
                data,
                page_number=number,
                attempt_id=attempt_id,
                source_artifact_id=source_id,
                limits=limits,
            )
            obs = result.observation
            stem = str(obs.observation_id)
            preview, overlay = f"{stem}.png", f"{stem}-overlay.png"
            observation, capture = f"{stem}.json", f"{stem}-capture.json"
            store(preview, result.preview_png)
            store(observation, obs.model_dump_json(indent=2).encode())
            store(capture, result.capture.model_dump_json(indent=2).encode())
            with Image.open(io.BytesIO(result.preview_png)) as image:
                painted = image.convert("RGB")
            draw = ImageDraw.Draw(painted)
            for region in obs.regions:
                box = region.canonical_bbox
                draw.rectangle(
                    (
                        box.x0 * painted.width,
                        box.y0 * painted.height,
                        box.x1 * painted.width,
                        box.y1 * painted.height,
                    ),
                    outline="#C85610",
                    width=2,
                )
            store(overlay, _png(painted))
            records.append(
                dict(
                    source=source_name,
                    source_sha256=info.source_sha256,
                    source_artifact_id=str(source_id),
                    page_number=number,
                    observation_id=stem,
                    observation=observation,
                    capture=capture,
                    preview=preview,
                    overlay=overlay,
                    rotation=info.pages[number - 1].rotation,
                )
            )
            articles.append(
                f"<article><h2>Native page {len(records)}</h2><p>Source {info.source_sha256}; "
                f"page {number}; rotation {info.pages[number - 1].rotation}; "
                f"crop {info.pages[number - 1].crop_box}; "
                f'observation {stem}</p><p><a href="{source_name}">Original</a> | '
                f'<a href="{observation}">Saved observation</a> | '
                f'<a href="{capture}">Raw acquisition</a></p>'
                f'<img src="{overlay}" alt="Native word overlays">'
                "<details><summary>Original preview</summary>"
                f'<img src="{preview}" alt="Original rendered page"></details>'
                f"<pre>{html.escape(obs.text or '')}</pre></article>"
            )
    store(
        "index.html",
        (
            '<!doctype html><meta charset="utf-8"><title>Native observation audit</title>'
            "<style>body{font-family:system-ui;max-width:1100px;margin:2rem auto}"
            "img{max-width:100%}"
            "article{border-top:1px solid #ccc;padding:1rem}p{overflow-wrap:anywhere}</style>"
            "<h1>Native observation audit</h1><p>Acquisition awaiting routing. "
            "These are not extracted fields.</p>" + "".join(articles)
        ).encode(),
    )
    manifest = (
        json.dumps(
            dict(
                schema_version="native-audit-v1",
                limits_sha256=canonical_sha256(limits),
                pages=records,
                artifacts=artifacts,
            ),
            indent=2,
        )
        + "\n"
    ).encode()
    _write(output / "manifest.json", manifest)
    _write(output / "READY", hashlib.sha256(manifest).hexdigest().encode())
    return output / "index.html"
