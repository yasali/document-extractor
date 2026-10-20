"""Pure trusted-source resolution and affine geometry; no semantic correctness verdict.

Raw polygons use the declared source frame, with a zero-origin source extent. Crop coordinates
use that same frame. source_to_canonical is the complete composite to the displayed top-left unit
square, including any preprocessing already performed. The preprocessing list is retained as
provenance and checked for invertibility, never applied a second time. Adapters must record the
actual composite; real overlay inspection is still required to verify adapter alignment.
"""

from math import isclose, isfinite
from typing import Literal
from uuid import UUID

from extraction_workbench.contracts import (
    AffineTransform,
    Attempt,
    CanonicalBox,
    Document,
    EvidenceReference,
    MappingUnit,
    ModelCall,
    PageGeometry,
    PageObservation,
    Point,
    SourceObject,
    SourceRegion,
    StrictRecord,
    TextToken,
)

SourceFrame = Literal["pdf_bottom_left_points", "pdf_top_left_points", "image_top_left_pixels"]


class EvidenceError(ValueError):
    """Fixed diagnostics suitable for logging; no source text or validation context."""


def _same(first: float, second: float) -> bool:
    # Numerical roundtrip comparison only; never relax bounds or clip coordinates.
    return isclose(first, second, rel_tol=1e-9, abs_tol=1e-9)


def apply_transform(transform: AffineTransform, point: Point) -> Point:
    """Column-vector convention: x'=a*x+c*y+e; y'=b*x+d*y+f."""
    try:
        transform = AffineTransform.model_validate(transform)
        point = Point.model_validate(point)
        return Point(
            x=transform.a * point.x + transform.c * point.y + transform.e,
            y=transform.b * point.x + transform.d * point.y + transform.f,
        )
    except (ValueError, TypeError, ArithmeticError):
        raise EvidenceError("invalid_geometry") from None


def inverse_transform(transform: AffineTransform) -> AffineTransform:
    try:
        transform = AffineTransform.model_validate(transform)
        determinant = transform.a * transform.d - transform.b * transform.c
        return AffineTransform(
            a=transform.d / determinant,
            b=-transform.b / determinant,
            c=-transform.c / determinant,
            d=transform.a / determinant,
            e=(transform.c * transform.f - transform.d * transform.e) / determinant,
            f=(transform.b * transform.e - transform.a * transform.f) / determinant,
        )
    except (ValueError, TypeError, ArithmeticError):
        raise EvidenceError("invalid_geometry") from None


def compose_transforms(transforms: tuple[AffineTransform, ...]) -> AffineTransform:
    """Apply transforms in their chronological tuple order; empty means identity."""
    try:
        if not isinstance(transforms, tuple):
            raise EvidenceError("invalid_geometry")
        result = AffineTransform(a=1.0, b=0.0, c=0.0, d=1.0, e=0.0, f=0.0)
        for value in transforms:
            following = AffineTransform.model_validate(value)
            result = AffineTransform(
                a=following.a * result.a + following.c * result.b,
                b=following.b * result.a + following.d * result.b,
                c=following.a * result.c + following.c * result.d,
                d=following.b * result.c + following.d * result.d,
                e=following.a * result.e + following.c * result.f + following.e,
                f=following.b * result.e + following.d * result.f + following.f,
            )
        inverse_transform(result)
        return result
    except (ValueError, TypeError, ArithmeticError):
        raise EvidenceError("invalid_geometry") from None


def _extent(
    width: float,
    height: float,
    crop: tuple[float, float, float, float] | None,
) -> tuple[float, float, float, float]:
    for value in (width, height):
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise EvidenceError("invalid_geometry")
        if not isfinite(value) or value <= 0:
            raise EvidenceError("invalid_geometry")
    if crop is None:
        return 0.0, 0.0, width, height
    if not isinstance(crop, tuple) or len(crop) != 4:
        raise EvidenceError("invalid_geometry")
    if any(
        isinstance(value, bool) or not isinstance(value, (int, float)) or not isfinite(value)
        for value in crop
    ):
        raise EvidenceError("invalid_geometry")
    x0, y0, x1, y1 = crop
    if not (0 <= x0 < x1 <= width and 0 <= y0 < y1 <= height):
        raise EvidenceError("invalid_geometry")
    return crop


def page_transform(
    *,
    source_width: float,
    source_height: float,
    source_frame: SourceFrame,
    crop_box: tuple[float, float, float, float] | None,
    rotation: int,
) -> AffineTransform:
    """Construct a crop/frame/cardinal-clockwise display map without preprocessing.

    Adapters with preprocessing compose their actual complete map explicitly. This helper never
    infers orientation from content, DPI or swapped bitmap dimensions.
    """
    try:
        x0, y0, x1, y1 = _extent(source_width, source_height, crop_box)
        if (
            source_frame
            not in {"pdf_bottom_left_points", "pdf_top_left_points", "image_top_left_pixels"}
            or type(rotation) is not int
            or rotation not in {0, 90, 180, 270}
        ):
            raise EvidenceError("invalid_geometry")
        width, height = x1 - x0, y1 - y0
        bottom = source_frame == "pdf_bottom_left_points"
        base = AffineTransform(
            a=1 / width,
            b=0.0,
            c=0.0,
            d=(-1 if bottom else 1) / height,
            e=-x0 / width,
            f=y1 / height if bottom else -y0 / height,
        )
        turns = {
            0: AffineTransform(a=1.0, b=0.0, c=0.0, d=1.0, e=0.0, f=0.0),
            90: AffineTransform(a=0.0, b=1.0, c=-1.0, d=0.0, e=1.0, f=0.0),
            180: AffineTransform(a=-1.0, b=0.0, c=0.0, d=-1.0, e=1.0, f=1.0),
            270: AffineTransform(a=0.0, b=-1.0, c=1.0, d=0.0, e=0.0, f=1.0),
        }
        return compose_transforms((base, turns[rotation]))
    except (ValueError, TypeError, ArithmeticError):
        raise EvidenceError("invalid_geometry") from None


def exif_pixel_transform(
    width: int, height: int, orientation: int
) -> tuple[AffineTransform, int, int]:
    """Encoded pixel edges -> EXIF-normalized pixel edges (centers use the same map).

    All eight states include reflections. This describes one actual normalization;
    callers with already-rendered pixels must use their existing complete display map.
    """
    if (
        type(width) is not int
        or type(height) is not int
        or min(width, height) <= 0
        or type(orientation) is not int
        or orientation not in range(1, 9)
    ):
        raise EvidenceError("invalid_geometry")
    coefficients = {
        1: (1, 0, 0, 1, 0, 0),
        2: (-1, 0, 0, 1, width, 0),
        3: (-1, 0, 0, -1, width, height),
        4: (1, 0, 0, -1, 0, height),
        5: (0, 1, 1, 0, 0, 0),
        6: (0, 1, -1, 0, height, 0),
        7: (0, -1, -1, 0, height, width),
        8: (0, -1, 1, 0, 0, width),
    }
    transform = AffineTransform(
        **dict(zip("abcdef", map(float, coefficients[orientation]), strict=True))
    )
    return (transform, height, width) if orientation >= 5 else (transform, width, height)


def canonical_box(polygon: tuple[Point, ...], geometry: PageGeometry) -> CanonicalBox:
    """Transform every vertex, check inverse roundtrips, then enclose; never clip."""
    try:
        geometry = PageGeometry.model_validate(geometry)
        extent = _extent(geometry.source_width, geometry.source_height, geometry.crop_box)
        if not isinstance(polygon, tuple) or len(polygon) < 3:
            raise EvidenceError("invalid_geometry")
        points = tuple(Point.model_validate(point) for point in polygon)
        x0, y0, x1, y1 = extent
        if any(not (x0 <= p.x <= x1 and y0 <= p.y <= y1) for p in points):
            raise EvidenceError("invalid_geometry")
        area = sum(
            left.x * right.y - right.x * left.y
            for left, right in zip(points, points[1:] + points[:1], strict=True)
        )
        if not isfinite(area) or area == 0:
            raise EvidenceError("invalid_geometry")
        inverse = inverse_transform(geometry.source_to_canonical)
        for recorded in geometry.preprocessing_transforms:
            inverse_transform(recorded)
        mapped = tuple(apply_transform(geometry.source_to_canonical, p) for p in points)
        for original, converted in zip(points, mapped, strict=True):
            restored = apply_transform(inverse, converted)
            if not (_same(original.x, restored.x) and _same(original.y, restored.y)):
                raise EvidenceError("invalid_geometry")
        return CanonicalBox(
            x0=min(p.x for p in mapped),
            y0=min(p.y for p in mapped),
            x1=max(p.x for p in mapped),
            y1=max(p.y for p in mapped),
        )
    except (ValueError, TypeError, ArithmeticError):
        raise EvidenceError("invalid_geometry") from None


class ResolvedEvidence(StrictRecord):
    reference: EvidenceReference
    raw_text: str | None
    canonical_bbox: CanonicalBox
    raw_polygon: tuple[Point, ...]
    geometry: PageGeometry


class EvidenceResolver:
    """A pure immutable-record snapshot supplied by trusted host storage, never provider output.

    This does not fetch files or prove that a caller-supplied snapshot was persisted. Journal and
    artifact ownership remain T005/T006 responsibilities. Source-only resolution is suitable for
    host classification/findings; mapped model fields must use resolve_model with their role.
    """

    def __init__(
        self,
        source: SourceObject,
        document: Document,
        attempt: Attempt,
        observations: tuple[PageObservation, ...],
    ) -> None:
        try:
            self._source = SourceObject.model_validate(source)
            document = Document.model_validate(document)
            self._attempt = Attempt.model_validate(attempt)
            if document.source_sha256 != self._source.content_sha256:
                raise EvidenceError("invalid_evidence")
            if self._attempt.document_id != document.document_id or not isinstance(
                observations, tuple
            ):
                raise EvidenceError("invalid_evidence")
            self._pages: dict[UUID, PageObservation] = {}
            self._regions: dict[UUID, tuple[PageObservation, SourceRegion]] = {}
            self._tokens: dict[UUID, TextToken] = {}
            page_numbers: set[int] = set()
            for value in observations:
                page = PageObservation.model_validate(value)
                if (
                    page.attempt_id != self._attempt.attempt_id
                    or page.page_number > self._source.page_count
                    or page.observation_id in self._pages
                    or page.page_number in page_numbers
                ):
                    raise EvidenceError("invalid_evidence")
                page_numbers.add(page.page_number)
                self._pages[page.observation_id] = page
                for region in page.regions:
                    if region.region_id in self._regions:
                        raise EvidenceError("invalid_evidence")
                    self._regions[region.region_id] = page, region
                for token in page.tokens:
                    if token.token_id in self._tokens:
                        raise EvidenceError("invalid_evidence")
                    self._tokens[token.token_id] = token
        except (ValueError, TypeError):
            raise EvidenceError("invalid_evidence") from None

    def _resolve(self, reference: EvidenceReference) -> ResolvedEvidence:
        try:
            ref = EvidenceReference.model_validate(reference)
            if (
                ref.document_sha256 != self._source.content_sha256
                or ref.attempt_id != self._attempt.attempt_id
                or ref.region_id not in self._regions
            ):
                raise EvidenceError("invalid_evidence")
            page, region = self._regions[ref.region_id]
            if (
                page.state != "observed"
                or page.geometry is None
                or (ref.observation_id, ref.page_number, ref.method)
                != (page.observation_id, page.page_number, page.method)
            ):
                raise EvidenceError("invalid_evidence")
            selected = []
            for identity in ref.token_ids:
                token = self._tokens.get(identity)
                if token is None or token.region_id != region.region_id:
                    raise EvidenceError("invalid_evidence")
                selected.append(token)
            selected.sort(key=lambda token: token.source_order)
            raw_text = None
            if ref.raw_span is not None:
                if region.text is None or ref.raw_span.end > len(region.text):
                    raise EvidenceError("invalid_evidence")
                if any(
                    token.raw_span.end <= ref.raw_span.start
                    or token.raw_span.start >= ref.raw_span.end
                    for token in selected
                ):
                    raise EvidenceError("invalid_evidence")
                raw_text = region.text[ref.raw_span.start : ref.raw_span.end]
            elif selected:
                if region.text is None:
                    raise EvidenceError("invalid_evidence")
                for left, right in zip(selected[:-1], selected[1:], strict=True):
                    gap = region.text[left.raw_span.end : right.raw_span.start]
                    if left.raw_span.end > right.raw_span.start or (gap and not gap.isspace()):
                        raise EvidenceError("invalid_evidence")
                raw_text = region.text[selected[0].raw_span.start : selected[-1].raw_span.end]
            box = canonical_box(region.raw_polygon, page.geometry)
            if not all(
                _same(a, b)
                for a, b in zip(
                    box.model_dump().values(),
                    region.canonical_bbox.model_dump().values(),
                    strict=True,
                )
            ):
                raise EvidenceError("invalid_geometry")
            return ResolvedEvidence(
                reference=ref,
                raw_text=raw_text,
                canonical_bbox=box,
                raw_polygon=region.raw_polygon,
                geometry=page.geometry,
            )
        except EvidenceError:
            raise
        except (ValueError, TypeError, KeyError):
            raise EvidenceError("invalid_evidence") from None

    def resolve(self, reference: EvidenceReference) -> ResolvedEvidence:
        result = self._resolve(reference)
        if result.reference.unit_id is not None:
            raise EvidenceError("invalid_evidence")
        return result

    def resolve_model(
        self,
        reference: EvidenceReference,
        *,
        unit: MappingUnit,
        call: ModelCall,
        role: str,
    ) -> ResolvedEvidence:
        try:
            unit, call = MappingUnit.model_validate(unit), ModelCall.model_validate(call)
            result = self._resolve(reference)
            ref = result.reference
            if (
                unit.attempt_id != self._attempt.attempt_id
                or (ref.unit_id, ref.call_id) != (unit.unit_id, call.call_id)
                or call.unit_id != unit.unit_id
                or call.unit_input_sha256 != unit.input_sha256
                or call.error is not None
                or call.response_artifact_id is None
                or unit.state not in {"mapping", "mapped"}
                or role not in unit.expected_roles
            ):
                raise EvidenceError("invalid_evidence")
            pages = {page.page_number for page in self._pages.values()}
            if not set(unit.page_numbers) <= pages:
                raise EvidenceError("invalid_evidence")
            primary = set(unit.primary_region_ids)
            for identity in primary:
                if (
                    identity not in self._regions
                    or self._regions[identity][0].page_number != unit.primary_page
                ):
                    raise EvidenceError("invalid_evidence")
            for identity in unit.primary_token_ids:
                if identity not in self._tokens or self._tokens[identity].region_id not in primary:
                    raise EvidenceError("invalid_evidence")
            for identity in unit.context_token_ids:
                if identity not in self._tokens:
                    raise EvidenceError("invalid_evidence")
                token_page = self._regions[self._tokens[identity].region_id][0].page_number
                if token_page not in unit.page_numbers:
                    raise EvidenceError("invalid_evidence")
            supplied = set(unit.primary_token_ids + unit.context_token_ids)
            context = [
                self._tokens[identity]
                for identity in unit.context_token_ids
                if self._tokens[identity].region_id == ref.region_id
            ]
            if not set(ref.token_ids) <= supplied or (ref.region_id not in primary and not context):
                raise EvidenceError("invalid_evidence")
            if ref.region_id not in primary and ref.raw_span is not None:
                # A context token does not expose the rest of its containing region to the model.
                region = self._regions[ref.region_id][1]
                cursor = ref.raw_span.start
                for token in sorted(context, key=lambda value: value.raw_span.start):
                    start, end = token.raw_span.start, token.raw_span.end
                    if end <= cursor or start >= ref.raw_span.end:
                        continue
                    if start > cursor:
                        gap = (region.text or "")[cursor:start]
                        if not gap.isspace():
                            raise EvidenceError("invalid_evidence")
                    cursor = max(cursor, end)
                if cursor < ref.raw_span.end:
                    raise EvidenceError("invalid_evidence")
            return result
        except EvidenceError:
            raise
        except (ValueError, TypeError, KeyError):
            raise EvidenceError("invalid_evidence") from None
