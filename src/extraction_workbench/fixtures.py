"""Independent, deterministic development sources and observable labels.

This module is a generation boundary, never an extraction dependency. It imports no normalizer,
mapper, scorer or expected-label loader. Generated labels/review pages are local private artifacts;
only content hashes and public provenance belong in the checked-in manifest. Procedural separation
is not OS-enforced label isolation. Generation and visual acceptance remain learner-owned.
"""

import argparse
import hashlib
import html
import io
import json
import os
import platform
import random
import sys
import tomllib
from collections import defaultdict
from dataclasses import dataclass
from importlib.metadata import version
from pathlib import Path
from typing import Any, Literal, Self

import pypdfium2 as pdfium  # type: ignore[import-untyped]
from PIL import Image, ImageDraw, ImageFilter, ImageOps
from pydantic import BaseModel, ConfigDict, Field, model_validator
from reportlab.lib.colors import HexColor  # type: ignore[import-untyped]
from reportlab.lib.pagesizes import A4  # type: ignore[import-untyped]
from reportlab.lib.utils import ImageReader  # type: ignore[import-untyped]
from reportlab.pdfbase.pdfmetrics import stringWidth  # type: ignore[import-untyped]
from reportlab.pdfgen.canvas import Canvas  # type: ignore[import-untyped]

_PLAN = (
    ("native_pdf", "invoice", "ordinary"),
    ("native_pdf", "quotation", "ordinary"),
    ("raster_pdf", "invoice", "scan"),
    ("png", "quotation", "image"),
    ("native_pdf", "invoice", "missing_tax"),
    ("native_pdf", "invoice", "zero_tax"),
    ("native_pdf", "quotation", "ambiguous_date"),
    ("native_pdf", "invoice", "wrong_total"),
    ("native_pdf", "invoice", "multi_page"),
    ("jpeg", "invoice", "unreadable_total"),
    ("native_pdf", "quotation", "decimal_comma"),
    ("native_pdf", "invoice", "negative"),
)


class FixtureError(ValueError):
    """Safe diagnostics; partial output stays unaccepted and is never overwritten."""


class _Record(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", frozen=True, hide_input_in_errors=True)


class FixtureCase(_Record):
    record_id: str
    family: Literal["dev-a", "dev-b", "dev-c", "dev-d"]
    split: Literal["development"]
    seed: int = Field(ge=0, le=4_294_967_295)
    source_format: Literal["native_pdf", "raster_pdf", "png", "jpeg"]
    document_type: Literal["invoice", "quotation"]
    variant: str
    smoke: bool


class FixtureConfig(_Record):
    schema_version: Literal["extract-fixtures-v1"]
    label_version: Literal["observable-labels-v1"]
    render_dpi: Literal[144]
    cases: tuple[FixtureCase, ...] = Field(min_length=12, max_length=12)

    @model_validator(mode="after")
    def initial_scope(self) -> Self:
        for index, (case, expected) in enumerate(zip(self.cases, _PLAN, strict=True), 1):
            if (
                case.record_id != f"dev-{index:03}"
                or case.family != f"dev-{'abcd'[(index - 1) % 4]}"
                or case.smoke != (index <= 10)
                or (case.source_format, case.document_type, case.variant) != expected
            ):
                raise ValueError("initial fixture scope differs from reviewed plan")
        return self


def load_config(path: Path) -> FixtureConfig:
    try:
        return FixtureConfig.model_validate_json(
            json.dumps(tomllib.loads(path.read_text()), allow_nan=False)
        )
    except (ValueError, TypeError, OSError):
        raise FixtureError("invalid_fixture_config") from None


@dataclass(frozen=True)
class _Printed:
    raw: str | None
    value: str | None
    status: Literal["extracted", "missing", "ambiguous", "unreadable"] = "extracted"


def _facts(case: FixtureCase) -> dict[str, _Printed]:
    """Explicit observable facts, not reverse-normalized extractor predictions."""
    family = "abcd".index(case.family[-1])
    supplier = (
        "Alder Supplies Ltd",
        "Birch Components Ltd",
        "Cedar Services Ltd",
        "Dune Studio Ltd",
    )[family]
    prefix = "INV" if case.document_type == "invoice" else "QTN"
    number = f"{prefix}-2026-{random.Random(case.seed).randrange(100000, 999999)}"
    facts = {
        "document_type": _Printed(case.document_type.upper(), case.document_type),
        "vendor_name": _Printed(supplier, supplier),
        "document_number": _Printed(number, number),
        "document_date": (
            _Printed("01/02/2026", None, "ambiguous")
            if case.variant == "ambiguous_date"
            else _Printed("2026-10-19", "2026-10-19")
        ),
        "currency": _Printed(
            ("USD", "EUR", "GBP", "SEK")[family], ("USD", "EUR", "GBP", "SEK")[family]
        ),
    }
    negative = case.variant == "negative"
    comma = case.variant == "decimal_comma"
    # Printed and expected strings are independent generation facts; no parsing/arithmetic.
    quantities = ("-2", "-1") if negative else ("2", "1")
    amounts = ("-80.00", "-20.00") if negative else ("80.00", "20.00")
    for index, (description, quantity, unit_price, total) in enumerate(
        zip(
            ("Returned supplies", "Delivery adjustment")
            if negative
            else ("Office supplies", "Delivery service"),
            quantities,
            ("40.00", "20.00"),
            amounts,
            strict=True,
        )
    ):
        for role, raw, expected in (
            ("description", description, description),
            ("quantity", quantity, quantity),
            ("unit_price", unit_price.replace(".", ",") if comma else unit_price, unit_price),
            ("printed_line_total", total.replace(".", ",") if comma else total, total),
        ):
            facts[f"line_items.{index}.{role}"] = _Printed(raw, expected)
    subtotal = "-100.00" if negative else "100.00"
    tax = "-20.00" if negative else "0.00" if case.variant == "zero_tax" else "20.00"
    total = (
        "-120.00"
        if negative
        else "999.00"
        if case.variant == "wrong_total"
        else "100.00"
        if case.variant in {"missing_tax", "zero_tax"}
        else "120.00"
    )
    facts["printed_subtotal"] = _Printed(
        subtotal.replace(".", ",") if comma else subtotal, subtotal
    )
    facts["printed_tax"] = (
        _Printed(None, None, "missing")
        if case.variant == "missing_tax"
        else _Printed(tax.replace(".", ",") if comma else tax, tax)
    )
    facts["printed_total"] = (
        _Printed(None, None, "unreadable")
        if case.variant == "unreadable_total"
        else _Printed(total.replace(".", ",") if comma else total, total)
    )
    return facts


def _master(
    case: FixtureCase, facts: dict[str, _Printed]
) -> tuple[bytes, dict[str, list[dict[str, Any]]]]:
    buffer = io.BytesIO()
    canvas = Canvas(buffer, pagesize=A4, invariant=1, pageCompression=1)
    canvas.setTitle(case.document_type.title())
    canvas.setAuthor("Synthetic document generator")
    width, height = A4
    family = "abcd".index(case.family[-1])
    accent = ("#183B56", "#365C47", "#544373", "#704A32")[family]
    marks: dict[str, list[dict[str, Any]]] = defaultdict(list)
    pages = ((0,), (1,)) if case.variant == "multi_page" else ((0, 1),)
    for page_number, row_indices in enumerate(pages, 1):

        def draw(
            role: str,
            x: float,
            y: float,
            size: int = 12,
            bold: bool = False,
            white: bool = False,
            *,
            page_index: int = page_number,
        ) -> None:
            item = facts[role]
            if item.status == "missing":
                return
            font = "Helvetica-Bold" if bold else "Helvetica"
            canvas.setFont(font, size)
            canvas.setFillColor(HexColor("#FFFFFF" if white else "#18232D"))
            if item.raw is None:
                # Visible illegibility with no hidden numeral ever drawn underneath.
                length = 82.0
                canvas.setFillColor(HexColor("#404040"))
                canvas.rect(x, y - 2, length, 14, fill=1, stroke=0)
                canvas.setStrokeColor(HexColor("#D0D0D0"))
                for offset in range(0, 78, 7):
                    canvas.line(x + offset, y - 1, x + offset + 5, y + 11)
            else:
                canvas.drawString(x, y, item.raw)
                length = stringWidth(item.raw, font, size)
            marks[role].append(
                {
                    "page_number": page_index,
                    "canonical_bbox": [
                        x / width,
                        (height - y - size) / height,
                        (x + length) / width,
                        (height - y + max(3, size * 0.3)) / height,
                    ],
                }
            )

        if family == 1:
            canvas.setFillColor(HexColor(accent))
            canvas.rect(0, height - 98, width, 98, fill=1, stroke=0)
            draw("document_type", 44, 791, 24, True, True)
            draw("vendor_name", 44, 762, 17, True, True)
            detail_x, detail_y = 44, 710
        elif family == 2:
            draw("document_type", 44, 786, 24, True)
            draw("vendor_name", 315, 791, 16, True)
            detail_x, detail_y = 315, 732
        elif family == 3:
            draw("document_type", 222, 790, 24, True)
            draw("vendor_name", 44, 746, 18, True)
            detail_x, detail_y = 44, 702
        else:
            draw("vendor_name", 44, 788, 18, True)
            draw("document_type", 380, 788, 24, True)
            detail_x, detail_y = 44, 730
        table_y = detail_y - 120
        for offset, (role, caption) in enumerate(
            (
                ("document_number", "Document no."),
                ("document_date", "Date"),
                ("currency", "Currency"),
            )
        ):
            canvas.setFont("Helvetica", 10)
            canvas.setFillColor(HexColor("#5A6772"))
            canvas.drawString(detail_x, detail_y - offset * 40 + 18, caption)
            draw(role, detail_x, detail_y - offset * 40)
        left = 44 + (12 if family in {1, 3} else 0)
        columns = (left, 337, 395, 483)
        canvas.setFillColor(HexColor(accent))
        canvas.rect(left - 8, table_y - 8, 551 - left, 28, fill=1, stroke=0)
        canvas.setFont("Helvetica-Bold", 10)
        canvas.setFillColor(HexColor("#FFFFFF"))
        for x, caption in zip(
            columns, ("Description", "Qty", "Unit price", "Line total"), strict=True
        ):
            canvas.drawString(x, table_y, caption)
        for position, index in enumerate(row_indices):
            y = table_y - 44 - position * 42
            for x, role in zip(
                columns,
                ("description", "quantity", "unit_price", "printed_line_total"),
                strict=True,
            ):
                draw(f"line_items.{index}.{role}", x, y)
            canvas.setStrokeColor(HexColor("#D8DFE5"))
            canvas.line(left - 8, y - 13, 543, y - 13)
        if page_number == len(pages):
            total_x, value_x = (44, 185) if family == 2 else (350, 483)
            for offset, (role, caption) in enumerate(
                (
                    ("printed_subtotal", "Subtotal"),
                    ("printed_tax", "Tax"),
                    ("printed_total", "Total"),
                )
            ):
                if facts[role].status == "missing":
                    continue
                y = 358 - offset * 32
                canvas.setFont("Helvetica-Bold" if role == "printed_total" else "Helvetica", 12)
                canvas.setFillColor(HexColor("#18232D"))
                canvas.drawString(total_x, y, caption)
                draw(role, value_x, y, 12, role == "printed_total")
        else:
            canvas.setFont("Helvetica", 11)
            canvas.setFillColor(HexColor("#5A6772"))
            canvas.drawString(left, 140, "Table continues on the next page.")
        canvas.setFont("Helvetica", 9)
        canvas.setFillColor(HexColor("#5A6772"))
        canvas.drawString(44, 46, "Synthetic training document")
        canvas.drawRightString(551, 46, f"Page {page_number} of {len(pages)}")
        canvas.showPage()
    canvas.save()
    return buffer.getvalue(), dict(marks)


def _render(data: bytes, dpi: int) -> list[Image.Image]:
    document = pdfium.PdfDocument(data)
    images = []
    try:
        for index in range(len(document)):
            page = document[index]
            try:
                bitmap = page.render(scale=dpi / 72)
                try:
                    images.append(bitmap.to_pil().convert("RGB"))
                finally:
                    bitmap.close()
            finally:
                page.close()
    finally:
        document.close()
    return images


def _image_bytes(image: Image.Image, fmt: str) -> bytes:
    stream = io.BytesIO()
    if fmt == "JPEG":
        image.save(stream, format=fmt, quality=90, subsampling=0, optimize=False, progressive=False)
    else:
        image.save(stream, format=fmt, optimize=False, compress_level=6)
    return stream.getvalue()


def _raster_pdf(images: list[Image.Image]) -> bytes:
    stream = io.BytesIO()
    canvas = Canvas(stream, pagesize=A4, invariant=1, pageCompression=1)
    for image in images:
        canvas.drawImage(ImageReader(image), 0, 0, width=A4[0], height=A4[1])
        canvas.showPage()
    canvas.save()
    return stream.getvalue()


def _json(value: Any) -> bytes:
    return (
        json.dumps(value, sort_keys=True, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
    ).encode()


def _write(path: Path, data: bytes) -> None:
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "wb") as stream:
        stream.write(data)


def _artifact(root: Path, relative: str, data: bytes, media_type: str) -> dict[str, Any]:
    _write(root / relative, data)
    return {
        "path": relative,
        "sha256": hashlib.sha256(data).hexdigest(),
        "byte_count": len(data),
        "media_type": media_type,
    }


def _review(record: dict[str, Any], labels: dict[str, Any]) -> str:
    rows = "".join(
        f"<tr><td>{html.escape(role)}</td><td>{item['status']}</td>"
        f"<td><pre>{html.escape(item['raw_text'] or '')}</pre></td>"
        f"<td><pre>{html.escape(item['value'] if item['value'] is not None else 'null')}"
        "</pre></td></tr>"
        for role, item in labels["fields"].items()
    )
    pages = "".join(
        f'<figure><figcaption>Page {index}</figcaption><img src="../{preview["path"]}" '
        f'alt="Source page {index}"><details><summary>Observable evidence overlay</summary>'
        f'<img src="overlays/{record["source"]["sha256"]}-{index}.png" '
        'alt="Evidence overlay"></details></figure>'
        for index, preview in enumerate(record["previews"], 1)
    )
    return (
        f'<article id="{record["record_id"]}"><h2>{record["record_id"]} - {record["family"]}</h2>'
        f'<p><a href="../{record["source"]["path"]}">Open original source</a> | '
        f'<a href="../private-labels/{record["record_id"]}.json">Observable labels</a></p>'
        f'<div class="pages">{pages}</div><table><thead><tr><th>Field</th><th>Status</th>'
        "<th>Printed text</th><th>Expected value</th></tr></thead>"
        f"<tbody>{rows}</tbody></table></article>"
    )


def generate(
    config_path: Path, output: Path, *, reference_manifest: Path | None = None
) -> dict[str, Any]:
    """Create a new isolated set. Existing/partial destinations are retained, never adopted.

    Library paths are trusted explicit operator/test inputs. CLI output is restricted to project
    var/. READY is written only after all artifacts and optional reference comparison succeed.
    """
    config = load_config(config_path)
    try:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.mkdir(mode=0o700)
    except FileExistsError:
        raise FixtureError("fixture_output_exists") from None
    except OSError:
        raise FixtureError("fixture_output_unavailable") from None
    try:
        for name in ("inputs", "previews", "private-labels", "review", "review/overlays", "faults"):
            (output / name).mkdir(mode=0o700)
        records: list[dict[str, Any]] = []
        articles = []
        for case in config.cases:
            facts = _facts(case)
            master, marks = _master(case, facts)
            images = _render(master, config.render_dpi)
            transforms: list[dict[str, Any]] = []
            if case.source_format != "native_pdf":
                images = [
                    ImageOps.grayscale(image).filter(ImageFilter.GaussianBlur(0.3)).convert("RGB")
                    for image in images
                ]
                transforms = [
                    {"operation": "rasterize", "dpi": config.render_dpi},
                    {"operation": "grayscale"},
                    {"operation": "gaussian_blur", "radius": 0.3},
                ]
            if case.source_format == "raster_pdf":
                data, extension, media_type = _raster_pdf(images), "pdf", "application/pdf"
                images = _render(data, config.render_dpi)
            elif case.source_format in {"png", "jpeg"}:
                extension = case.source_format
                media_type = "image/png" if extension == "png" else "image/jpeg"
                data = _image_bytes(images[0], "PNG" if extension == "png" else "JPEG")
                with Image.open(io.BytesIO(data)) as decoded:
                    images = [decoded.convert("RGB")]
                if extension == "jpeg":
                    transforms.append({"operation": "jpeg_encode", "quality": 90, "subsampling": 0})
            else:
                data, extension, media_type = master, "pdf", "application/pdf"
            digest = hashlib.sha256(data).hexdigest()
            source = _artifact(output, f"inputs/{digest}.{extension}", data, media_type)
            previews = []
            for page_number, image in enumerate(images, 1):
                preview = _artifact(
                    output,
                    f"previews/{digest}-{page_number}.png",
                    _image_bytes(image, "PNG"),
                    "image/png",
                )
                preview.update(
                    parent_sha256=digest,
                    page_number=page_number,
                    family=case.family,
                    split=case.split,
                )
                previews.append(preview)
                overlay = image.copy()
                drawing = ImageDraw.Draw(overlay)
                for boxes in marks.values():
                    for box in boxes:
                        if box["page_number"] == page_number:
                            x0, y0, x1, y1 = box["canonical_bbox"]
                            drawing.rectangle(
                                (
                                    x0 * image.width,
                                    y0 * image.height,
                                    x1 * image.width,
                                    y1 * image.height,
                                ),
                                outline="#C85610",
                                width=2,
                            )
                _write(
                    output / f"review/overlays/{digest}-{page_number}.png",
                    _image_bytes(overlay, "PNG"),
                )
            labels = {
                "schema_version": config.label_version,
                "record_id": case.record_id,
                "source_sha256": digest,
                "row_count": 2,
                "fields": {
                    role: {
                        "status": item.status,
                        "value": item.value,
                        "raw_text": item.raw,
                        "evidence": marks.get(role, []),
                    }
                    for role, item in facts.items()
                },
            }
            label_bytes = _json(labels)
            _write(output / f"private-labels/{case.record_id}.json", label_bytes)
            record = {
                "record_id": case.record_id,
                "family": case.family,
                "split": case.split,
                "seed": case.seed,
                "document_type": case.document_type,
                "source_format": case.source_format,
                "page_count": len(images),
                "source": source,
                "previews": previews,
                "scan_transforms": transforms,
                "observable_labels_sha256": hashlib.sha256(label_bytes).hexdigest(),
            }
            records.append(record)
            articles.append(_review(record, labels))
        if len({record["source"]["sha256"] for record in records}) != 12:
            raise FixtureError("fixture_source_collision")
        faults = []
        for name, payload in (
            ("malformed-json", b"{not-json}"),
            ("missing-required-keys", b"{}"),
            ("truncated-json", b'{"fields":['),
        ):
            faults.append(_artifact(output, f"faults/{name}.txt", payload, "text/plain"))
        review = (
            '<!doctype html><html lang="en"><meta charset="utf-8">'
            "<title>Initial development fixture review</title>"
            "<style>body{font:16px system-ui;margin:32px;color:#18232d;max-width:1250px}"
            "article{border-top:3px solid #183b56;margin-top:48px;padding-top:16px}"
            "img{width:100%;max-width:650px}figure{margin:0 0 24px}"
            ".pages{display:flex;gap:24px;align-items:start}.pages figure{flex:1}"
            "table{border-collapse:collapse;width:100%}"
            "td,th{padding:10px;text-align:left;border-bottom:1px solid #ccd5dd}"
            "pre{white-space:pre-wrap;margin:0}summary{cursor:pointer;padding:12px 0}</style>"
            "<h1>Initial development fixtures</h1><p>Inspect every page against "
            "the observable labels. Confirm missing, ambiguous and unreadable fields, "
            "plus evidence overlays. This is a local label review, not an extraction result.</p>"
            + "".join(articles)
            + "</html>"
        )
        _write(output / "review/index.html", review.encode())
        manifest = {
            "schema_version": config.schema_version,
            "label_version": config.label_version,
            "generator_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "configuration_sha256": hashlib.sha256(config_path.read_bytes()).hexdigest(),
            "runtime": {
                "python": platform.python_version(),
                **{name: version(name) for name in ("reportlab", "pillow", "pypdfium2")},
            },
            "label_access": "procedural_development_only",
            "records": records,
            "smoke_record_ids": [case.record_id for case in config.cases if case.smoke],
            "fault_payloads": faults,
        }
        if (
            reference_manifest is not None
            and json.loads(reference_manifest.read_text()) != manifest
        ):
            raise FixtureError("fixture_reference_mismatch")
        manifest_bytes = _json(manifest)
        _write(output / "manifest.json", manifest_bytes)
        _write(output / "READY", (hashlib.sha256(manifest_bytes).hexdigest() + "\n").encode())
        return manifest
    except FixtureError:
        raise
    except Exception:
        raise FixtureError("fixture_generation_failed") from None


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Generate the reviewed twelve development fixtures."
    )
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2]
    if not args.output.resolve().is_relative_to(root / "var"):
        parser.error("output must be a new directory beneath this project's var/")
    try:
        generate(
            args.config,
            args.output,
            reference_manifest=root / "data/manifests/extract-initial.json",
        )
    except FixtureError as error:
        print(str(error), file=sys.stderr)
        return 1
    print("Generated 12 development sources; 10 smoke cases. Reference hashes match.")
    print(f"Review: {(args.output / 'review/index.html').resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
