"""Bounded, independent corpus preparation; no extraction or evaluation authority.

Development labels are procedural-only private artifacts. Protected definitions are authored and
run by the learner in a separately restricted context. Public validation checks structure, not
external access controls or semantic label correctness. No protected layout defaults live here.
"""

import argparse
import hashlib
import html
import io
import json
import platform
import sys
import tomllib
from collections import Counter
from importlib.metadata import version
from pathlib import Path
from typing import Annotated, Any, Literal, Self, TypeVar

from PIL import Image, ImageDraw, ImageFilter, ImageOps
from pydantic import BaseModel, ConfigDict, Field, model_validator
from reportlab.lib.pagesizes import A4  # type: ignore[import-untyped]
from reportlab.pdfbase.pdfmetrics import stringWidth  # type: ignore[import-untyped]
from reportlab.pdfgen.canvas import Canvas  # type: ignore[import-untyped]

from extraction_workbench import fixtures

SHA = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
Identity = Annotated[str, Field(pattern=r"^[a-zA-Z0-9][a-zA-Z0-9:_-]{0,79}$")]
Timestamp = Annotated[str, Field(pattern=r"^20\d\d-\d\d-\d\dT\d\d:\d\d:\d\dZ$")]
Family = Literal["dev-a", "dev-b", "dev-c", "dev-d", "held-e", "held-f"]
SourceFormat = Literal["native_pdf", "raster_pdf", "png", "jpeg"]
Variant = Literal[
    "ordinary",
    "scan",
    "image",
    "missing_tax",
    "zero_tax",
    "ambiguous_date",
    "wrong_total",
    "multi_page",
    "unreadable_total",
    "decimal_comma",
    "negative",
]
INITIAL_GENERATOR = "73843863e7372bd55f8caa7551fe785b28fa269766d2feab97b8d660fd1e53c8"
BASE_ROLES = (
    "document_type",
    "vendor_name",
    "document_number",
    "document_date",
    "currency",
    "printed_subtotal",
    "printed_tax",
    "printed_total",
)
ROW_ROLES = ("description", "quantity", "unit_price", "printed_line_total")
MAX_INPUT = 4_194_304
MAX_ARTIFACT = 20_971_520
Model = TypeVar("Model", bound=BaseModel)


class CorpusError(ValueError):
    """Safe finite diagnostics; never echo private input or paths."""


class _Strict(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", frozen=True, hide_input_in_errors=True)


class DevCase(fixtures.FixtureCase):
    variant: Variant
    smoke: Literal[False]


class DevConfig(_Strict):
    schema_version: Literal["extract-full-development-v1"]
    label_version: Literal["observable-labels-v1"]
    render_dpi: Literal[144]
    cases: tuple[DevCase, ...] = Field(min_length=68, max_length=68)

    @model_validator(mode="after")
    def scope(self) -> Self:
        if [c.record_id for c in self.cases] != [f"dev-{i:03}" for i in range(13, 81)]:
            raise ValueError("addition identities")
        if len({c.seed for c in self.cases}) != 68:
            raise ValueError("addition seeds")
        for family, digital, scan in (
            ("dev-a", 7, 10),
            ("dev-b", 8, 9),
            ("dev-c", 8, 9),
            ("dev-d", 8, 9),
        ):
            cases = [c for c in self.cases if c.family == family]
            if (
                sum(c.source_format == "native_pdf" for c in cases),
                sum(c.source_format != "native_pdf" for c in cases),
            ) != (digital, scan):
                raise ValueError("addition distribution")
        if any(
            c.variant == "multi_page" and c.source_format in {"png", "jpeg"} for c in self.cases
        ):
            raise ValueError("image cannot silently lose pages")
        return self


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _bytes(path: Path, limit: int = MAX_INPUT) -> bytes:
    try:
        if path.is_symlink() or not path.is_file():
            raise CorpusError("invalid_input_file")
        with path.open("rb") as stream:
            data = stream.read(limit + 1)
        if len(data) > limit:
            raise CorpusError("input_limit")
        return data
    except OSError:
        raise CorpusError("input_unavailable") from None


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise CorpusError("duplicate_json_key")
        result[key] = value
    return result


def _json_read(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(
            _bytes(path), object_pairs_hook=_unique_object, parse_constant=_reject_constant
        )
        if not isinstance(value, dict):
            raise CorpusError("invalid_json_object")
        return value
    except CorpusError:
        raise
    except (ValueError, UnicodeError):
        raise CorpusError("invalid_json_input") from None


def _reject_constant(value: str) -> None:
    raise CorpusError("invalid_json_constant")


def load_dev_config(path: Path) -> DevConfig:
    try:
        return DevConfig.model_validate_json(json.dumps(tomllib.loads(_bytes(path).decode())))
    except (ValueError, TypeError, UnicodeError):
        raise CorpusError("invalid_dev_config") from None


def _parse[Model: BaseModel](model: type[Model], value: Any, code: str) -> Model:
    try:
        return model.model_validate_json(json.dumps(value, allow_nan=False))
    except (ValueError, TypeError, OverflowError):
        raise CorpusError(code) from None


class Fact(_Strict):
    status: Literal["extracted", "missing", "ambiguous", "unreadable"]
    raw_text: str | None = Field(max_length=240)
    value: str | None = Field(max_length=240)

    @model_validator(mode="after")
    def meaning(self) -> Self:
        if self.status == "extracted" and (not self.raw_text or not self.value):
            raise ValueError("extracted requires printed and expected strings")
        if self.status == "ambiguous" and (not self.raw_text or self.value is not None):
            raise ValueError("ambiguous requires visible text and null value")
        if self.status in {"missing", "unreadable"} and (
            self.raw_text is not None or self.value is not None
        ):
            raise ValueError("missing/unreadable cannot hide a value")
        return self


class Position(_Strict):
    page_number: int = Field(ge=1, le=5)
    x: float = Field(ge=10, le=580, allow_inf_nan=False)
    y: float = Field(ge=15, le=810, allow_inf_nan=False)
    font_size: int = Field(ge=8, le=24)


class Placement(Position):
    role: str = Field(min_length=1, max_length=60)


class Caption(Position):
    text: str = Field(min_length=1, max_length=240)


class Layout(_Strict):
    """Data-only A4 drawing schema. No paths, fonts, code, URLs or family-specific defaults."""

    schema_version: Literal["extract-layout-v1"]
    page_count: int = Field(ge=1, le=5)
    row_count: int = Field(ge=0, le=20)
    fields: dict[str, Fact] = Field(min_length=8, max_length=88)
    placements: tuple[Placement, ...] = Field(max_length=88)
    captions: tuple[Caption, ...] = Field(max_length=100)

    @model_validator(mode="after")
    def complete(self) -> Self:
        roles = {
            *BASE_ROLES,
            *(f"line_items.{i}.{r}" for i in range(self.row_count) for r in ROW_ROLES),
        }
        expected = {r for r, f in self.fields.items() if f.status != "missing"}
        placed = [p.role for p in self.placements]
        if set(self.fields) != roles or set(placed) != expected or len(placed) != len(expected):
            raise ValueError("exact observable role coverage")
        pages = {p.page_number for p in (*self.placements, *self.captions)}
        if pages != set(range(1, self.page_count + 1)):
            raise ValueError("complete page membership")
        for p in self.placements:
            text = self.fields[p.role].raw_text
            self._fit(p, text)
        for caption in self.captions:
            self._fit(caption, caption.text)
        return self

    @staticmethod
    def _fit(position: Position, text: str | None) -> None:
        if text is not None and (not text or any(ord(c) < 32 or ord(c) > 126 for c in text)):
            raise ValueError("renderer supports visible ASCII only")
        width = 82 if text is None else stringWidth(text, "Helvetica", position.font_size)
        if position.x + width > A4[0] - 10 or position.y + position.font_size > A4[1] - 10:
            raise ValueError("drawing extends beyond page")


class Derivative(_Strict):
    derivative_id: Identity
    page_number: int = Field(ge=1, le=5)
    sha256: SHA
    parent_sha256: SHA
    family: Family
    split: Literal["development", "held_out"]


class PublicRecord(_Strict):
    record_id: Identity
    family: Family
    split: Literal["development", "held_out"]
    source_format: SourceFormat
    document_type: Literal["invoice", "quotation"]
    page_count: int = Field(ge=1, le=5)
    source_sha256: SHA
    observable_labels_sha256: SHA
    private_provenance_sha256: SHA
    derivatives: tuple[Derivative, ...] = Field(min_length=1, max_length=5)

    @model_validator(mode="after")
    def lineage(self) -> Self:
        if (
            self.family.startswith("dev-") != (self.split == "development")
            or [d.page_number for d in self.derivatives] != list(range(1, self.page_count + 1))
            or any(
                (d.parent_sha256, d.family, d.split)
                != (self.source_sha256, self.family, self.split)
                for d in self.derivatives
            )
        ):
            raise ValueError("derivative/family/split lineage")
        if self.source_format in {"png", "jpeg"} and self.page_count != 1:
            raise ValueError("single image source")
        return self


class Boundary(_Strict):
    schema_version: Literal["extract-boundary-attestation-v1"]
    operator: Identity
    restricted_principal: Identity
    ordinary_principal: Identity
    policy: Literal["separate_environment", "enforced_account_boundary"]
    observation: Literal["ordinary_denied_restricted_allowed"]
    execution_kind: Literal["learner_observed_external"]
    canary_receipt_sha256: SHA
    policy_receipt_sha256: SHA
    prepared_manifest_sha256: SHA
    attested_at: Timestamp

    @model_validator(mode="after")
    def principals(self) -> Self:
        if self.restricted_principal == self.ordinary_principal:
            raise ValueError("distinct actual principals required")
        return self


class Runtime(_Strict):
    python: str = Field(pattern=r"^[0-9][0-9a-zA-Z.+-]{0,39}$")
    reportlab: str = Field(pattern=r"^[0-9][0-9a-zA-Z.+-]{0,39}$")
    pillow: str = Field(pattern=r"^[0-9][0-9a-zA-Z.+-]{0,39}$")
    pypdfium2: str = Field(pattern=r"^[0-9][0-9a-zA-Z.+-]{0,39}$")


class PublicExport(_Strict):
    schema_version: Literal["extract-protected-public-v1"]
    generator_sha256: SHA
    configuration_sha256: SHA
    private_manifest_sha256: SHA
    runtime: Runtime
    boundary: Boundary
    records: tuple[PublicRecord, ...] = Field(min_length=40, max_length=40)

    @model_validator(mode="after")
    def complete(self) -> Self:
        _validate_records(self.records, ("held-e", "held-f"))
        if self.boundary.prepared_manifest_sha256 != self.private_manifest_sha256:
            raise ValueError("boundary is not bound to prepared manifest")
        return self


class Review(_Strict):
    schema_version: Literal["extract-corpus-review-v1"]
    manifest_sha256: SHA
    reviewer: Identity
    visual_review: Literal["accepted"]
    source_record_ids: tuple[Identity, ...] = Field(min_length=80, max_length=80)
    labels_and_overlays_reviewed: Literal[True]
    reviewed_at: Timestamp


def _validate_records(records: tuple[PublicRecord, ...], families: tuple[str, ...]) -> None:
    if Counter(r.family for r in records) != Counter({f: 20 for f in families}):
        raise ValueError("twenty sources per family")
    for family in families:
        if sum(r.source_format == "native_pdf" for r in records if r.family == family) != 10:
            raise ValueError("ten digital and ten scan-like sources per family")
    if len({r.record_id for r in records}) != len(records):
        raise ValueError("duplicate record identity")
    sources = {r.source_sha256: r.record_id for r in records}
    if len(sources) != len(records):
        raise ValueError("duplicate source bytes")
    derivative_ids: set[str] = set()
    owners: dict[str, str] = dict(sources)
    for record in records:
        for d in record.derivatives:
            if d.derivative_id in derivative_ids or owners.get(d.sha256, record.record_id) != (
                record.record_id
            ):
                raise ValueError("derivative alias or crossing")
            derivative_ids.add(d.derivative_id)
            owners[d.sha256] = record.record_id


def read_public_export(path: Path) -> PublicExport:
    return _parse(PublicExport, _json_read(path), "invalid_public_export")


def _new_root(output: Path) -> None:
    try:
        if not output.parent.is_dir() or output.parent.is_symlink():
            raise CorpusError("output_parent_unavailable")
        output.mkdir(mode=0o700)
    except FileExistsError:
        raise CorpusError("output_exists") from None
    except OSError:
        raise CorpusError("output_unavailable") from None


def _member(root: Path, relative: str) -> Path:
    path = Path(relative)
    if path.is_absolute() or not path.parts or any(p in {".", ".."} for p in path.parts):
        raise CorpusError("unsafe_member_path")
    current = root
    if root.is_symlink():
        raise CorpusError("unsafe_member_path")
    for part in path.parts:
        current = current / part
        if current.is_symlink():
            raise CorpusError("unsafe_member_path")
    if not current.resolve().is_relative_to(root.resolve()):
        raise CorpusError("unsafe_member_path")
    return current


def _checked_member(root: Path, item: dict[str, Any]) -> bytes:
    data = _bytes(_member(root, item["path"]), MAX_ARTIFACT)
    if _sha(data) != item["sha256"] or len(data) != item["byte_count"]:
        raise CorpusError("member_hash_mismatch")
    return data


def _ready(root: Path) -> tuple[dict[str, Any], str]:
    data = _bytes(_member(root, "manifest.json"))
    sha = _sha(data)
    if _bytes(_member(root, "READY"), 65) != (sha + "\n").encode():
        raise CorpusError("ready_mismatch")
    return _json_read(root / "manifest.json"), sha


def _finish(root: Path, manifest: dict[str, Any]) -> None:
    data = fixtures._json(manifest)
    fixtures._write(root / "manifest.json", data)
    fixtures._write(root / "READY", (_sha(data) + "\n").encode())


def _runtime() -> dict[str, str]:
    return {
        "python": platform.python_version(),
        **{n: version(n) for n in ("reportlab", "pillow", "pypdfium2")},
    }


def _public(record: dict[str, Any], provenance: str) -> PublicRecord:
    return _parse(
        PublicRecord,
        {
            "record_id": record["record_id"],
            "family": record["family"],
            "split": record["split"],
            "source_format": record["source_format"],
            "document_type": record["document_type"],
            "page_count": record["page_count"],
            "source_sha256": record["source"]["sha256"],
            "observable_labels_sha256": record["observable_labels_sha256"],
            "private_provenance_sha256": provenance,
            "derivatives": [
                {
                    "derivative_id": f"{record['record_id']}:page:{p['page_number']}",
                    **{
                        k: p[k]
                        for k in ("page_number", "sha256", "parent_sha256", "family", "split")
                    },
                }
                for p in record["previews"]
            ],
        },
        "invalid_record",
    )


def _publish_source(
    root: Path,
    record_id: str,
    family: str,
    split: str,
    source_format: str,
    document_type: str,
    master: bytes,
    fields: dict[str, Any],
    marks: dict[str, Any],
    row_count: int,
) -> dict[str, Any]:
    images = fixtures._render(master, 144)
    transforms: list[dict[str, Any]] = []
    if source_format != "native_pdf":
        images = [
            ImageOps.grayscale(i).filter(ImageFilter.GaussianBlur(0.3)).convert("RGB")
            for i in images
        ]
        transforms = [
            {"operation": "rasterize", "dpi": 144},
            {"operation": "grayscale"},
            {"operation": "gaussian_blur", "radius": 0.3},
        ]
    if source_format == "raster_pdf":
        data, ext, media = fixtures._raster_pdf(images), "pdf", "application/pdf"
        images = fixtures._render(data, 144)
    elif source_format in {"png", "jpeg"}:
        if len(images) != 1:
            raise CorpusError("single_image_page_loss")
        ext, media = source_format, f"image/{source_format}"
        data = fixtures._image_bytes(images[0], "PNG" if ext == "png" else "JPEG")
        with Image.open(io.BytesIO(data)) as decoded:
            images = [decoded.convert("RGB")]
        if ext == "jpeg":
            transforms.append({"operation": "jpeg_encode", "quality": 90, "subsampling": 0})
    else:
        data, ext, media = master, "pdf", "application/pdf"
    sha = _sha(data)
    source = fixtures._artifact(root, f"inputs/{sha}.{ext}", data, media)
    previews = []
    for n, image in enumerate(images, 1):
        p = fixtures._artifact(
            root, f"previews/{sha}-{n}.png", fixtures._image_bytes(image, "PNG"), "image/png"
        )
        p.update(parent_sha256=sha, page_number=n, family=family, split=split)
        previews.append(p)
    labels = {
        "schema_version": "observable-labels-v1",
        "record_id": record_id,
        "source_sha256": sha,
        "row_count": row_count,
        "fields": {r: {**v, "evidence": marks.get(r, [])} for r, v in fields.items()},
    }
    data = fixtures._json(labels)
    fixtures._write(root / f"private-labels/{record_id}.json", data)
    return {
        "record_id": record_id,
        "family": family,
        "split": split,
        "source_format": source_format,
        "document_type": document_type,
        "page_count": len(images),
        "source": source,
        "previews": previews,
        "scan_transforms": transforms,
        "observable_labels_sha256": _sha(data),
    }


def _dirs(output: Path) -> None:
    for name in (
        "inputs",
        "previews",
        "private-labels",
        "review",
        "learner-review",
        "learner-review/overlays",
    ):
        (output / name).mkdir(mode=0o700)


def _reviews(root: Path, records: list[dict[str, Any]]) -> dict[str, Any]:
    """Operator-only label access. Ordinary mentor review uses source-only review/index.html."""
    articles, private_articles, overlays = [], [], []
    for r in records:
        rid = html.escape(r["record_id"])
        pages = "".join(
            f"<figure><figcaption>Page {p['page_number']}</figcaption>"
            f'<img src="../{p["path"]}" alt="{rid} page {p["page_number"]}">'
            "</figure>"
            for p in r["previews"]
        )
        articles.append(
            f'<article id="{rid}"><h2>{rid} — {r["family"]}</h2>'
            f'<a href="../{r["source"]["path"]}">Original source</a>{pages}</article>'
        )
        labels = _json_read(root / f"private-labels/{r['record_id']}.json")
        for p in r["previews"]:
            with Image.open(root / p["path"]) as source_image:
                overlay = source_image.convert("RGB")
            draw = ImageDraw.Draw(overlay)
            for field in labels["fields"].values():
                for box in field["evidence"]:
                    if box["page_number"] == p["page_number"]:
                        x0, y0, x1, y1 = box["canonical_bbox"]
                        draw.rectangle(
                            (
                                x0 * overlay.width,
                                y0 * overlay.height,
                                x1 * overlay.width,
                                y1 * overlay.height,
                            ),
                            outline="#C85610",
                            width=2,
                        )
            overlays.append(
                fixtures._artifact(
                    root,
                    f"learner-review/overlays/{r['source']['sha256']}-{p['page_number']}.png",
                    fixtures._image_bytes(overlay, "PNG"),
                    "image/png",
                )
            )
        private_articles.append(fixtures._review(r, labels))
    prefix = (
        '<!doctype html><html lang="en"><meta charset="utf-8">'
        '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; '
        "img-src 'self'; style-src 'unsafe-inline'\">"
        "<style>body{font:16px system-ui;max-width:1100px;margin:32px auto}"
        "article{border-top:2px solid #888;padding:24px 0}img{max-width:650px;width:100%}"
        "table{border-collapse:collapse}td,th{border:1px solid #bbb;padding:8px}"
        "pre{white-space:pre-wrap}</style>"
    )
    source = (
        prefix + "<title>Sources only</title><h1>Source review</h1>"
        f"<p>{len(records)} sources. No expected fields appear here. Acceptance is separate.</p>"
        + "".join(articles)
        + "</html>"
    ).encode()
    private = (
        prefix + "<title>Learner-only observable label audit</title>"
        "<h1>Learner label and overlay audit</h1><p>Procedural separation only. "
        "Compare every printed field, status and evidence box with the original; "
        f"record acceptance only after all {len(records)} sources are inspected.</p>"
        + "".join(private_articles)
        + "</html>"
    ).encode()
    fixtures._write(root / "review/index.html", source)
    fixtures._write(root / "learner-review/index.html", private)
    return {
        "visual_review": "unreviewed",
        "source_gallery_sha256": _sha(source),
        "learner_gallery_sha256": _sha(private),
        "overlays": overlays,
    }


def generate_development(
    config_path: Path,
    initial_root: Path,
    output: Path,
    *,
    reference: Path,
) -> dict[str, Any]:
    config = load_dev_config(config_path)
    initial, initial_sha = _ready(initial_root)
    if (
        initial != _json_read(reference)
        or initial.get("generator_sha256") != INITIAL_GENERATOR
        or _sha(_bytes(Path(fixtures.__file__))) != INITIAL_GENERATOR
        or len(initial.get("records", [])) != 12
        or initial.get("smoke_record_ids") != [f"dev-{i:03}" for i in range(1, 11)]
    ):
        raise CorpusError("initial_provenance_mismatch")
    seeds = {r["seed"] for r in initial["records"]}
    if seeds.intersection(c.seed for c in config.cases):
        raise CorpusError("initial_seed_collision")
    _new_root(output)
    try:
        _dirs(output)
        records = list(initial["records"])
        for record in records:
            for artifact in [record["source"], *record["previews"]]:
                fixtures._write(
                    _member(output, artifact["path"]), _checked_member(initial_root, artifact)
                )
            relative = f"private-labels/{record['record_id']}.json"
            data = _bytes(_member(initial_root, relative))
            if _sha(data) != record["observable_labels_sha256"]:
                raise CorpusError("initial_label_hash_mismatch")
            fixtures._write(output / relative, data)
        generator = _sha(_bytes(Path(__file__)))
        for case in config.cases:
            facts = fixtures._facts(case)
            # A versioned explicit identity, independent of random collisions or normalization.
            number = f"{'INV' if case.document_type == 'invoice' else 'QTN'}-{case.record_id}"
            facts["document_number"] = fixtures._Printed(number, number)
            master, marks = fixtures._master(case, facts)
            fields = {
                r: {"status": f.status, "raw_text": f.raw, "value": f.value}
                for r, f in facts.items()
            }
            record = _publish_source(
                output,
                case.record_id,
                case.family,
                case.split,
                case.source_format,
                case.document_type,
                master,
                fields,
                marks,
                2,
            )
            record.update(seed=case.seed, variant=case.variant, generator_sha256=generator)
            records.append(record)
        public = tuple(_public(r, _sha(fixtures._json(r))) for r in records)
        _validate_records(public, ("dev-a", "dev-b", "dev-c", "dev-d"))
        review = _reviews(output, records)
        template = {
            "schema_version": "extract-corpus-review-v1",
            "manifest_sha256": None,
            "reviewer": None,
            "visual_review": "unreviewed",
            "source_record_ids": [r["record_id"] for r in records],
            "labels_and_overlays_reviewed": False,
            "reviewed_at": None,
        }
        fixtures._write(output / "review-template.json", fixtures._json(template))
        manifest = {
            "schema_version": config.schema_version,
            "label_version": config.label_version,
            "status": "protected_unverified",
            "quality_gate": "not_assessed",
            "generator_sha256": generator,
            "configuration_sha256": _sha(_bytes(config_path)),
            "runtime": _runtime(),
            "label_access": "procedural_development_only",
            "lineage": {
                "initial_manifest_sha256": initial_sha,
                "initial_ready_sha256": _sha(_bytes(initial_root / "READY", 65)),
                "initial_generator_sha256": INITIAL_GENERATOR,
                "initial_record_ids": [r["record_id"] for r in records[:12]],
                "initial_configuration_sha256": initial["configuration_sha256"],
            },
            "records": records,
            "public_records": [r.model_dump(mode="json") for r in public],
            "smoke_record_ids": initial["smoke_record_ids"],
            "review": review,
        }
        _finish(output, manifest)
        return manifest
    except CorpusError:
        raise
    except Exception:
        raise CorpusError("development_generation_failed_partial_retained") from None


def _layout_master(layout: Layout) -> tuple[bytes, dict[str, Any]]:
    stream = io.BytesIO()
    canvas = Canvas(stream, pagesize=A4, invariant=1, pageCompression=1)
    marks: dict[str, Any] = {}
    for page in range(1, layout.page_count + 1):
        for caption in layout.captions:
            if caption.page_number == page:
                canvas.setFont("Helvetica", caption.font_size)
                canvas.drawString(caption.x, caption.y, caption.text)
        for p in layout.placements:
            if p.page_number != page:
                continue
            fact = layout.fields[p.role]
            canvas.setFont("Helvetica", p.font_size)
            if fact.raw_text is None:
                width = 82.0
                canvas.setFillColorRGB(0.25, 0.25, 0.25)
                canvas.rect(p.x, p.y - 2, width, p.font_size + 2, fill=1, stroke=0)
                canvas.setFillColorRGB(0, 0, 0)
            else:
                width = stringWidth(fact.raw_text, "Helvetica", p.font_size)
                canvas.drawString(p.x, p.y, fact.raw_text)
            marks[p.role] = [
                {
                    "page_number": page,
                    "canonical_bbox": [
                        p.x / A4[0],
                        (A4[1] - p.y - p.font_size) / A4[1],
                        (p.x + width) / A4[0],
                        (A4[1] - p.y + max(3, p.font_size * 0.3)) / A4[1],
                    ],
                }
            ]
        canvas.showPage()
    canvas.save()
    return stream.getvalue(), marks


def render_layout(value: dict[str, Any], output: Path) -> dict[str, Any]:
    """Generic small renderer; caller supplies all facts and placements. No family defaults."""
    layout: Layout = _parse(Layout, value, "invalid_layout")
    _new_root(output)
    _dirs(output)
    master, marks = _layout_master(layout)
    record = _publish_source(
        output,
        "layout-control",
        "dev-a",
        "development",
        "native_pdf",
        "invoice",
        master,
        {r: f.model_dump(mode="json") for r, f in layout.fields.items()},
        marks,
        layout.row_count,
    )
    # Stable standalone convenience artifact; bundle operations use record-bound private labels.
    fixtures._write(
        output / "private-labels.json", _bytes(output / "private-labels/layout-control.json")
    )
    _finish(output, record)
    return record


class PrivateCase(_Strict):
    record_id: Identity
    family: Literal["held-e", "held-f"]
    split: Literal["held_out"]
    seed: int = Field(ge=0, le=4_294_967_295)
    source_format: SourceFormat
    document_type: Literal["invoice", "quotation"]
    layout: Layout

    @model_validator(mode="after")
    def source_shape(self) -> Self:
        if self.source_format in {"png", "jpeg"} and self.layout.page_count != 1:
            raise ValueError("single image source")
        if self.layout.fields["document_type"].value != self.document_type:
            raise ValueError("explicit type disagrees")
        return self


class ProtectedDefinition(_Strict):
    schema_version: Literal["extract-protected-definition-v1"]
    cases: tuple[PrivateCase, ...] = Field(min_length=40, max_length=40)

    @model_validator(mode="after")
    def scope(self) -> Self:
        if len({c.record_id for c in self.cases}) != 40 or len({c.seed for c in self.cases}) != 40:
            raise ValueError("unique identities and seeds")
        for family in ("held-e", "held-f"):
            cases = [c for c in self.cases if c.family == family]
            if len(cases) != 20 or sum(c.source_format == "native_pdf" for c in cases) != 10:
                raise ValueError("twenty per family; ten digital")
        return self


def prepare_protected(definition_path: Path, output: Path) -> dict[str, Any]:
    """Restricted learner context ONLY. No actual definitions may be sent to ordinary agents."""
    definition: ProtectedDefinition = _parse(
        ProtectedDefinition, _json_read(definition_path), "invalid_protected_definition"
    )
    _new_root(output)
    try:
        _dirs(output)
        fixtures._write(output / "private-definition.json", _bytes(definition_path))
        records, public = [], []
        for c in definition.cases:
            master, marks = _layout_master(c.layout)
            record = _publish_source(
                output,
                c.record_id,
                c.family,
                c.split,
                c.source_format,
                c.document_type,
                master,
                {r: f.model_dump(mode="json") for r, f in c.layout.fields.items()},
                marks,
                c.layout.row_count,
            )
            provenance = {"definition": c.model_dump(mode="json"), "record": record}
            public.append(_public(record, _sha(fixtures._json(provenance))))
            records.append(record)
        _validate_records(tuple(public), ("held-e", "held-f"))
        review = _reviews(output, records)
        manifest = {
            "schema_version": "extract-protected-prepared-v1",
            "boundary_status": "unverified",
            "quality_gate": "not_assessed",
            "generator_sha256": _sha(_bytes(Path(__file__))),
            "runtime": _runtime(),
            "configuration_sha256": _sha(_bytes(definition_path)),
            "records": records,
            "public_records": [p.model_dump(mode="json") for p in public],
            "review": review,
        }
        _finish(output, manifest)
        return manifest
    except CorpusError:
        raise
    except Exception:
        raise CorpusError("protected_generation_failed_partial_retained") from None


def export_protected(prepared: Path, boundary_path: Path, output: Path) -> PublicExport:
    """Run in the restricted context; copy only the resulting public.json to ordinary context."""
    manifest, sha = _ready(prepared)
    if manifest.get("schema_version") != "extract-protected-prepared-v1":
        raise CorpusError("invalid_protected_preparation")
    # Verify private bytes locally; never print them or include their paths in the public export.
    _verify_record_files(prepared, manifest["records"])
    definition_path = _member(prepared, "private-definition.json")
    if _sha(_bytes(definition_path)) != manifest["configuration_sha256"]:
        raise CorpusError("private_definition_changed")
    definition = _parse(
        ProtectedDefinition, _json_read(definition_path), "invalid_protected_definition"
    )
    public = []
    for c, r in zip(definition.cases, manifest["records"], strict=True):
        if (c.record_id, c.family, c.split, c.source_format, c.document_type) != (
            r["record_id"],
            r["family"],
            r["split"],
            r["source_format"],
            r["document_type"],
        ):
            raise CorpusError("private_record_join_mismatch")
        provenance = {"definition": c.model_dump(mode="json"), "record": r}
        public.append(_public(r, _sha(fixtures._json(provenance))).model_dump(mode="json"))
    if public != manifest["public_records"]:
        raise CorpusError("public_private_record_join_mismatch")
    value = {
        "schema_version": "extract-protected-public-v1",
        "generator_sha256": manifest["generator_sha256"],
        "configuration_sha256": manifest["configuration_sha256"],
        "private_manifest_sha256": sha,
        "runtime": manifest["runtime"],
        "boundary": _json_read(boundary_path),
        "records": manifest["public_records"],
    }
    exported: PublicExport = _parse(PublicExport, value, "invalid_public_export")
    _new_root(output)
    fixtures._write(output / "public.json", fixtures._json(exported.model_dump(mode="json")))
    return exported


def _verify_record_files(root: Path, records: list[dict[str, Any]]) -> None:
    for r in records:
        for member in [r["source"], *r["previews"]]:
            _checked_member(root, member)
        if (
            _sha(_bytes(_member(root, f"private-labels/{r['record_id']}.json")))
            != (r["observable_labels_sha256"])
        ):
            raise CorpusError("label_hash_mismatch")


def _verify_initial_lineage(dev: dict[str, Any]) -> None:
    # The checked-in reference is public provenance, never actual expected-label bodies.
    reference_path = Path(__file__).resolve().parents[2] / "data/manifests/extract-initial.json"
    reference = _json_read(reference_path)
    initial_sha = _sha(fixtures._json(reference))
    expected = {
        "initial_manifest_sha256": initial_sha,
        "initial_ready_sha256": _sha((initial_sha + "\n").encode()),
        "initial_generator_sha256": INITIAL_GENERATOR,
        "initial_record_ids": [r["record_id"] for r in reference["records"]],
        "initial_configuration_sha256": reference["configuration_sha256"],
    }
    if dev.get("lineage") != expected or dev.get("records", [])[:12] != reference["records"]:
        raise CorpusError("initial_lineage_mismatch")


def assemble_full(
    dev_root: Path, export_path: Path, review_path: Path, output: Path
) -> dict[str, Any]:
    """Validate permitted public attestations. Does not test the external access boundary."""
    dev, sha = _ready(dev_root)
    if dev.get("schema_version") != "extract-full-development-v1":
        raise CorpusError("invalid_development_manifest")
    _verify_initial_lineage(dev)
    exported = read_public_export(export_path)
    review: Review = _parse(Review, _json_read(review_path), "invalid_review")
    records = tuple(_parse(PublicRecord, r, "invalid_record") for r in dev["public_records"])
    try:
        _validate_records(records, ("dev-a", "dev-b", "dev-c", "dev-d"))
        _validate_records(
            (*records, *exported.records), ("dev-a", "dev-b", "dev-c", "dev-d", "held-e", "held-f")
        )
    except ValueError:
        raise CorpusError("invalid_full_distribution_or_lineage") from None
    ids = [r.record_id for r in records]
    if (
        review.manifest_sha256 != sha
        or len(set(review.source_record_ids)) != 80
        or set(review.source_record_ids) != set(ids)
        or dev["smoke_record_ids"] != [f"dev-{i:03}" for i in range(1, 11)]
    ):
        raise CorpusError("review_or_smoke_mismatch")
    # Hash-only readback; actual label bodies are not parsed here.
    _verify_record_files(dev_root, dev["records"])
    if [_public(r, _sha(fixtures._json(r))) for r in dev["records"]] != list(records):
        raise CorpusError("public_private_record_join_mismatch")
    for member in dev["review"]["overlays"]:
        _checked_member(dev_root, member)
    for relative, key in (
        ("review/index.html", "source_gallery_sha256"),
        ("learner-review/index.html", "learner_gallery_sha256"),
    ):
        if _sha(_bytes(_member(dev_root, relative), MAX_ARTIFACT)) != dev["review"][key]:
            raise CorpusError("review_artifact_changed")
    full = {
        "schema_version": "extract-full-public-v1",
        "preparation": "attested_complete",
        "quality_gate": "not_assessed",
        "access_control_verification": "external_learner_attestation_only",
        "development_manifest_sha256": sha,
        "protected_export_sha256": _sha(_bytes(export_path)),
        "review_receipt_sha256": _sha(_bytes(review_path)),
        "development_lineage": dev["lineage"],
        "development_generator_sha256": dev["generator_sha256"],
        "development_configuration_sha256": dev["configuration_sha256"],
        "development_runtime": dev["runtime"],
        "label_version": dev["label_version"],
        "development_generation": [
            {
                "record_id": r["record_id"],
                "seed": r["seed"],
                "scan_transforms": r["scan_transforms"],
                "generator_sha256": r.get("generator_sha256", INITIAL_GENERATOR),
            }
            for r in dev["records"]
        ],
        "protected_provenance": exported.model_dump(mode="json", exclude={"records"}),
        "smoke_record_ids": dev["smoke_record_ids"],
        "records": [r.model_dump(mode="json") for r in (*records, *exported.records)],
    }
    _new_root(output)
    _finish(output, full)
    return full


def main() -> int:
    parser = argparse.ArgumentParser(description="Independent corpus preparation; no extraction.")
    sub = parser.add_subparsers(dest="command", required=True)
    dev = sub.add_parser("development", help="Copy initial 12 and generate 68 in a fresh root")
    dev.add_argument("--config", type=Path, required=True)
    dev.add_argument("--initial", type=Path, required=True)
    dev.add_argument("--output", type=Path, required=True)
    protected = sub.add_parser("prepare-protected", help="Restricted learner context ONLY")
    protected.add_argument("--definition", type=Path, required=True)
    protected.add_argument("--output", type=Path, required=True)
    export = sub.add_parser("export-protected", help="Restricted learner context ONLY")
    export.add_argument("--prepared", type=Path, required=True)
    export.add_argument("--boundary", type=Path, required=True)
    export.add_argument("--output", type=Path, required=True)
    assemble = sub.add_parser("assemble", help="Public-only protected evidence and dev review")
    assemble.add_argument("--development", type=Path, required=True)
    assemble.add_argument("--public-export", type=Path, required=True)
    assemble.add_argument("--review", type=Path, required=True)
    assemble.add_argument("--output", type=Path, required=True)
    schema = sub.add_parser("schema", help="Public data-only schemas; no private examples")
    schema.add_argument("--kind", choices=("definition", "boundary", "review"), required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2]
    if args.command == "schema":
        models: dict[str, type[BaseModel]] = {
            "definition": ProtectedDefinition,
            "boundary": Boundary,
            "review": Review,
        }
        print(json.dumps(models[args.kind].model_json_schema(), indent=2))
        return 0
    if not args.output.resolve().is_relative_to((root / "var").resolve()):
        parser.error("output must be a fresh directory under this checkout's var/")
    try:
        if args.command == "development":
            result = generate_development(
                args.config,
                args.initial,
                args.output,
                reference=root / "data/manifests/extract-initial.json",
            )
            summary = {
                "case_count": len(result["records"]),
                "status": result["status"],
                "smoke_case_count": len(result["smoke_record_ids"]),
                "visual_review": "unreviewed",
                "quality_gate": "not_assessed",
            }
        elif args.command == "prepare-protected":
            result = prepare_protected(args.definition, args.output)
            summary = {"case_count": len(result["records"]), "boundary_status": "unverified"}
        elif args.command == "export-protected":
            exported = export_protected(args.prepared, args.boundary, args.output)
            summary = {"case_count": len(exported.records), "boundary": "externally_attested"}
        else:
            result = assemble_full(args.development, args.public_export, args.review, args.output)
            summary = {
                "case_count": len(result["records"]),
                "preparation": result["preparation"],
                "quality_gate": "not_assessed",
            }
        print(json.dumps(summary, sort_keys=True))
        return 0
    except CorpusError as error:
        print(str(error), file=sys.stderr)
        return 1
    except (OSError, ValueError, KeyError, TypeError):
        print("corpus_operation_failed_partial_retained", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
