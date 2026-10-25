"""Conservative source-backed boundaries and native rules over complete saved observations.

T014 classifies boundaries; T015/T023 propose native fields and explicitly continued table rows.
The English line grammars and geometric assembly are versioned recognition heuristics, not a
semantic guarantee. In particular, reference headers can cause false alarms and colliding
business identifiers can conceal bundles. See docs/evidence/extract/T014.md for the frozen scope.
"""

import re
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from dataclasses import field as dataclass_field
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Final, Literal, cast
from uuid import UUID, uuid5

from extraction_workbench.audit_gate import (
    AuditAuthorization,
    AuditGateError,
    audit_identity,
    verify_audit,
)
from extraction_workbench.config import ProcessingProfile, canonical_sha256
from extraction_workbench.contracts import (
    Attempt,
    CurrencyField,
    DescriptionField,
    Document,
    DocumentDateField,
    DocumentNumber,
    DocumentNumberField,
    EvidenceReference,
    Failure,
    FieldProposal,
    Finding,
    LineItem,
    MappingUnit,
    Method,
    ModelCall,
    MoneyField,
    PageNumber,
    PageObservation,
    RawSpan,
    Sha256,
    SourceObject,
    StrictRecord,
    TextToken,
    VendorField,
)
from extraction_workbench.evidence import EvidenceError, EvidenceResolver, ResolvedEvidence
from extraction_workbench.normalization import NormalizationError, Normalizer, Role
from extraction_workbench.provider_contracts import (
    UNIT_POLICY,
    FrozenEvidence,
    FrozenUnit,
    MappingPlan,
    ProposedField,
    UnitContent,
    UnitContractError,
    UnitDeclaration,
    UnitResponse,
    encoded,
    parse_response,
    sha,
)

BOUNDARY_VERSION: Final = "extract-boundary-v1"
LABEL_PAIR_VERSION: Final = "extract-boundary-label-pair-v2"
ROBUST_PAIR_VERSION: Final = "extract-boundary-label-pair-v4"
SWEDISH_INVOICE_BOUNDARY_VERSION: Final = "extract-boundary-swedish-invoice-v1"
VERTICAL_PAIR_VERSION: Final = "extract-boundary-label-pair-v3"
BoundaryPolicy = Literal[
    "extract-boundary-v1",
    "extract-boundary-label-pair-v2",
    "extract-boundary-label-pair-v3",
    "extract-boundary-label-pair-v4",
    "extract-boundary-swedish-invoice-v1",
    "extract-document-llm-boundary-v1",
]
DocumentType = Literal["invoice", "quotation"]
_TYPE = r"(?P<type>tax\s+invoice|invoice|quotation|quote)"
_LABEL = r"(?:number|no\.?|#)"
_NAMED_LABEL = r"(?:number|no\.?)(?:\s*:\s*|\s+)"
_ID = r"[A-Za-z0-9][A-Za-z0-9._/-]{0,127}"
_TYPED_NUMBER = re.compile(
    rf"{_TYPE}(?:\s+{_NAMED_LABEL}|\s*[#:]\s*)(?P<number>{_ID})", re.I | re.ASCII
)
_BARE_NUMBER = re.compile(rf"{_TYPE}\s+(?P<number>{_ID})", re.I | re.ASCII)
_HEADING = re.compile(rf"{_TYPE}\s*:?(?:\s+(?:continued|\(continued\)))?", re.I)
_GENERIC_NUMBER = re.compile(
    rf"(?:(?:document\s+)?{_NAMED_LABEL}|#\s*)(?P<number>{_ID})", re.I | re.ASCII
)
_NUMBER_PREFIX = re.compile(rf"(?:{_TYPE}\s*|document\s+)?{_LABEL}(?:\s|:|$)", re.I)
_PAGE = re.compile(r"page\s+([0-9]{1,2})\s*(?:of|/)\s*([0-9]{1,2})", re.I)
_PAGE_PREFIX = re.compile(r"page\s+[0-9]+\s*(?:of|/)", re.I)


class BoundaryError(ValueError):
    """Invalid trusted input snapshot; fixed safe text without source or parser details."""


class BoundaryAnchor(StrictRecord):
    kind: Literal["type", "identity", "pagination", "continuation", "unresolved"]
    document_type: DocumentType | None
    document_number: DocumentNumber | None
    page_index: int | None
    page_total: int | None
    evidence: tuple[EvidenceReference, ...]


class BoundaryPageLink(StrictRecord):
    page_number: PageNumber
    relationship: Literal["identity", "pagination_continuation", "single_page_heading"]
    evidence: tuple[EvidenceReference, ...]


class BoundaryDecision(StrictRecord):
    policy_version: BoundaryPolicy
    document_type: DocumentType | None
    document_number: DocumentNumber | None
    anchors: tuple[BoundaryAnchor, ...]
    page_links: tuple[BoundaryPageLink, ...]
    diagnostics: tuple[str, ...]
    failure: Failure | None

    @property
    def accepted(self) -> bool:
        return self.failure is None


@dataclass(frozen=True)
class _Piece:
    text: str
    reference: EvidenceReference
    left: float
    top: float
    right: float
    bottom: float

    @property
    def height(self) -> float:
        return self.bottom - self.top

    @property
    def center(self) -> float:
        return (self.top + self.bottom) / 2


@dataclass(frozen=True)
class _Line:
    pieces: tuple[_Piece, ...]

    @property
    def text(self) -> str:
        return " ".join(" ".join(p.text.split()) for p in self.pieces)

    @property
    def evidence(self) -> tuple[EvidenceReference, ...]:
        return tuple(p.reference for p in self.pieces)


def _lines(
    source: SourceObject, page: PageObservation, resolver: EvidenceResolver
) -> tuple[tuple[_Line, ...], str | None]:
    """Resolve every region before using geometry. Never fabricate line boxes or raw text."""
    tokens_by_region: dict[UUID, list[tuple[UUID, RawSpan]]] = {}
    for token in page.tokens:
        tokens_by_region.setdefault(token.region_id, []).append((token.token_id, token.raw_span))
    pieces = []
    for region in page.regions:
        text = region.text
        if text is None or not text.strip():
            return (), "unreadable_region"
        if any(c in text.strip() for c in "\r\n\v\f\x85\u2028\u2029"):
            return (), "unsupported_multiline_region"
        if page.method is None or page.geometry is None:
            return (), "incomplete_page_coverage"
        start, end = len(text) - len(text.lstrip()), len(text.rstrip())
        reference = EvidenceReference(
            document_sha256=source.content_sha256,
            attempt_id=page.attempt_id,
            observation_id=page.observation_id,
            page_number=page.page_number,
            region_id=region.region_id,
            token_ids=tuple(
                identity
                for identity, span in tokens_by_region.get(region.region_id, [])
                if span.end > start and span.start < end
            ),
            raw_span=RawSpan(start=start, end=end),
            method=page.method,
            unit_id=None,
            call_id=None,
        )
        resolved = resolver.resolve(reference)
        box = resolved.canonical_bbox
        width, height = page.geometry.bitmap_width, page.geometry.bitmap_height
        pieces.append(
            _Piece(
                text[start:end],
                reference,
                box.x0 * width,
                box.y0 * height,
                box.x1 * width,
                box.y1 * height,
            )
        )
    # Raw page text cannot hide words for which no inspectable source region was supplied.
    if Counter((page.text or "").split()) != Counter(
        word for piece in pieces for word in piece.text.split()
    ):
        return (), "unanchored_page_text"

    # Fixed first-piece baseline avoids transitive drift. Work is bounded by observation contracts.
    bands: list[list[_Piece]] = []
    for piece in sorted(pieces, key=lambda p: (p.center, p.left, p.top, p.right)):
        first = bands[-1][0] if bands else None
        if first is None or abs(piece.center - first.center) > min(piece.height, first.height) / 2:
            bands.append([piece])
        else:
            bands[-1].append(piece)
    lines: list[_Line] = []
    for band in bands:
        run: list[_Piece] = []
        for piece in sorted(band, key=lambda p: (p.left, p.top, p.right)):
            if run:
                previous = run[-1]
                if piece.left < previous.right:
                    return (), "overlapping_text_regions"
                if piece.left - previous.right > 2 * max(previous.height, piece.height):
                    lines.append(_Line(tuple(run)))
                    run = []
            run.append(piece)
        if run:
            lines.append(_Line(tuple(run)))
    return tuple(lines), None


def _document_type(text: str) -> DocumentType:
    return "invoice" if "invoice" in text.lower() else "quotation"


def _anchor(
    kind: Literal["type", "identity", "pagination", "continuation", "unresolved"],
    line: _Line,
    *,
    document_type: DocumentType | None = None,
    number: str | None = None,
    pagination: tuple[int, int] | None = None,
    preceding: _Line | None = None,
) -> BoundaryAnchor:
    return BoundaryAnchor(
        kind=kind,
        document_type=document_type,
        document_number=number,
        page_index=pagination[0] if pagination else None,
        page_total=pagination[1] if pagination else None,
        evidence=(preceding.evidence if preceding else ()) + line.evidence,
    )


def _adjacent(heading: _Line, number: _Line) -> bool:
    a, b = heading.pieces[0], number.pieces[0]
    return 0 <= b.top - a.bottom <= 2 * max(a.height, b.height) and abs(a.left - b.left) <= 2 * max(
        a.height, b.height
    )


def _scan(lines: tuple[_Line, ...]) -> tuple[BoundaryAnchor, ...]:
    anchors = []
    for index, line in enumerate(lines):
        text = line.text
        typed = _TYPED_NUMBER.fullmatch(text)
        bare = _BARE_NUMBER.fullmatch(text)
        if typed or (bare and any(c.isdigit() for c in bare["number"])):
            match = typed or bare
            assert match is not None
            anchors.append(
                _anchor(
                    "identity",
                    line,
                    document_type=_document_type(match["type"]),
                    number=match["number"],
                )
            )
            continue
        heading = _HEADING.fullmatch(text)
        if heading:
            anchors.append(_anchor("type", line, document_type=_document_type(heading["type"])))
            continue
        number = _GENERIC_NUMBER.fullmatch(text)
        previous = lines[index - 1] if index else None
        preceding_heading = _HEADING.fullmatch(previous.text) if previous else None
        if number and previous and preceding_heading and _adjacent(previous, line):
            anchors.append(
                _anchor(
                    "identity",
                    line,
                    document_type=_document_type(preceding_heading["type"]),
                    number=number["number"],
                    preceding=previous,
                )
            )
            continue
        pagination = _PAGE.fullmatch(text)
        if pagination:
            anchors.append(
                _anchor("pagination", line, pagination=(int(pagination[1]), int(pagination[2])))
            )
        elif text.lower() in {"continued", "continued from previous page"}:
            anchors.append(_anchor("continuation", line))
        elif _NUMBER_PREFIX.match(text) or _PAGE_PREFIX.match(text):
            anchors.append(_anchor("unresolved", line))
    return tuple(anchors)


def _boundary_bands(lines: tuple[_Line, ...]) -> list[list[_Line]]:
    """Existing fixed-first-piece baseline tolerance; never merge source regions or boxes."""
    bands: list[list[_Line]] = []
    for line in lines:
        first = bands[-1][0].pieces[0] if bands else None
        piece = line.pieces[0]
        if first is None or abs(piece.center - first.center) > min(piece.height, first.height) / 2:
            bands.append([line])
        else:
            bands[-1].append(line)
    return bands


def _scan_label_pairs(lines: tuple[_Line, ...]) -> tuple[BoundaryAnchor, ...]:
    """Pair only a unique empty number label/right run; v1 segmentation stays unchanged.

    A whole baseline must contain exactly these two runs. All original pieces must satisfy
    the same fixed-first-piece tolerance; competing/intervening text is never discarded.
    The existing scanner still owns number grammar, preceding heading and its adjacency.
    """
    empty = re.compile(rf"(?:(?:document\s+)?{_LABEL})\s*:?", re.I)
    combined = []
    for band in _boundary_bands(lines):
        if len(band) == 2 and empty.fullmatch(band[0].text):
            label, value = band
            first = label.pieces[0]
            pair = _Line(label.pieces + value.pieces)
            if (
                all(
                    abs(p.center - first.center) <= min(p.height, first.height) / 2
                    for p in pair.pieces
                )
                and value.pieces[0].left >= label.pieces[-1].right
                and _GENERIC_NUMBER.fullmatch(pair.text)
            ):
                combined.append(pair)
                continue
        combined.extend(band)
    return _scan(tuple(combined))


def _scan_vertical_pairs(lines: tuple[_Line, ...]) -> tuple[BoundaryAnchor, ...]:
    """Explicit v3: a remote unique heading plus an isolated immediate vertical pair.

    Preserve v2 recognition and every other unresolved/type/identity/pagination anchor.
    Source pairing uses existing adjacency and grammar, not model or expected-value facts.
    """
    anchors = _scan_label_pairs(lines)
    headings = [(line, match) for line in lines if (match := _HEADING.fullmatch(line.text))]
    if len(headings) != 1:
        return anchors
    heading, match = headings[0]
    empty = re.compile(rf"(?:(?:document\s+)?{_LABEL})\s*:?", re.I)
    bands = _boundary_bands(lines)
    replacements: dict[tuple[UUID, ...], BoundaryAnchor] = {}

    def isolated(band: list[_Line]) -> bool:
        first = band[0].pieces[0]
        return len(band) == 1 and all(
            abs(p.center - first.center) <= min(p.height, first.height) / 2 for p in band[0].pieces
        )

    for index, band in enumerate(bands[:-1]):
        if not isolated(band) or not empty.fullmatch(band[0].text):
            continue
        label = band[0]
        following = bands[index + 1]
        if not isolated(following):
            continue
        value = following[0]
        combined = _Line(label.pieces + value.pieces)
        number = _GENERIC_NUMBER.fullmatch(combined.text)
        if number is None or not _adjacent(label, value):
            continue
        # A second immediately following eligible run is competing evidence, not a tie-break.
        if index + 2 < len(bands) and any(
            _adjacent(label, other)
            and _GENERIC_NUMBER.fullmatch(_Line(label.pieces + other.pieces).text)
            for other in bands[index + 2]
        ):
            continue
        replacements[tuple(ref.region_id for ref in label.evidence)] = _anchor(
            "identity",
            combined,
            document_type=_document_type(match["type"]),
            number=number["number"],
            preceding=heading,
        )
    return tuple(
        replacements.get(tuple(ref.region_id for ref in anchor.evidence), anchor)
        if anchor.kind == "unresolved"
        else anchor
        for anchor in anchors
    )


def _scan_robust_pairs(lines: tuple[_Line, ...]) -> tuple[BoundaryAnchor, ...]:
    """Explicit v3: a remote unique heading plus an isolated immediate vertical pair.

    Preserve v2 recognition and every other unresolved/type/identity/pagination anchor.
    Source pairing uses existing adjacency and grammar, not model or expected-value facts.
    """
    anchors = _scan_label_pairs(lines)
    headings = [(line, match) for line in lines if (match := _HEADING.fullmatch(line.text))]
    if len(headings) != 1:
        return anchors
    heading, match = headings[0]
    empty = re.compile(rf"(?:(?:document\s+)?{_LABEL})\s*:?", re.I)
    bands = _boundary_bands(lines)
    replacements: dict[tuple[UUID, ...], BoundaryAnchor] = {}

    def isolated(band: list[_Line]) -> bool:
        first = band[0].pieces[0]
        return len(band) == 1 and all(
            abs(p.center - first.center) <= min(p.height, first.height) / 2 for p in band[0].pieces
        )

    for index, band in enumerate(bands[:-1]):
        if not isolated(band) or not empty.fullmatch(band[0].text):
            continue
        label = band[0]
        following = bands[index + 1]
        if not isolated(following):
            continue
        value = following[0]
        combined = _Line(label.pieces + value.pieces)
        number = _GENERIC_NUMBER.fullmatch(combined.text)
        if number is None or not _adjacent(label, value):
            continue
        # A second immediately following eligible run is competing evidence, not a tie-break.
        if index + 2 < len(bands) and any(
            _empty_role(other) is None
            and _inline_metadata(other) is None
            and _adjacent(label, other)
            and _GENERIC_NUMBER.fullmatch(_Line(label.pieces + other.pieces).text)
            for other in bands[index + 2]
        ):
            continue
        replacements[tuple(ref.region_id for ref in label.evidence)] = _anchor(
            "identity",
            combined,
            document_type=_document_type(match["type"]),
            number=number["number"],
            preceding=heading,
        )
    return tuple(
        replacements.get(tuple(ref.region_id for ref in anchor.evidence), anchor)
        if anchor.kind == "unresolved"
        else anchor
        for anchor in anchors
    )


def _failure(
    document: Document,
    attempt: Attempt,
    code: str,
    diagnostics: tuple[str, ...],
    anchors: tuple[BoundaryAnchor, ...] = (),
) -> BoundaryDecision:
    messages = {
        "multiple_documents": (
            "Separate business-document identities detected; upload one document per file."
        ),
        "unclassifiable_document": (
            "One business-document boundary could not be established from the source."
        ),
        "invalid_evidence": "Saved observations contain invalid evidence associations.",
        "invalid_geometry": "Saved evidence geometry could not be verified.",
    }
    return BoundaryDecision(
        policy_version=BOUNDARY_VERSION,
        document_type=None,
        document_number=None,
        anchors=anchors,
        page_links=(),
        diagnostics=diagnostics,
        failure=Failure(
            code=code,
            message=messages[code],
            stage="document_boundary",
            document_id=document.document_id,
            attempt_id=attempt.attempt_id,
            page_number=None,
            unit_id=None,
            limit_name=None,
            configured_limit=None,
            observed_value=None,
            retryable=False,
        ),
    )


def _check_document_boundary(
    source: SourceObject,
    document: Document,
    attempt: Attempt,
    observations: tuple[PageObservation, ...],
    scanner: Callable[[tuple[_Line, ...]], tuple[BoundaryAnchor, ...]],
) -> BoundaryDecision:
    """Pure host classification. Success is a boundary proposal, never a complete extraction.

    The caller supplies a trusted storage snapshot; this does not read or authenticate files.
    Invalid records raise BoundaryError; recognized boundary/coverage failures retain diagnostics.
    """
    try:
        source = SourceObject.model_validate(source)
        document = Document.model_validate(document)
        attempt = Attempt.model_validate(attempt)
        if not isinstance(observations, tuple) or len(observations) > source.page_count:
            raise BoundaryError("invalid_evidence")
        resolver = EvidenceResolver(source, document, attempt, observations)
        pages = tuple(
            sorted(
                (PageObservation.model_validate(p) for p in observations),
                key=lambda p: p.page_number,
            )
        )
    except (ValueError, TypeError):
        raise BoundaryError("invalid_evidence") from None
    if tuple(p.page_number for p in pages) != tuple(range(1, source.page_count + 1)) or any(
        p.state != "observed" for p in pages
    ):
        return _failure(document, attempt, "unclassifiable_document", ("incomplete_page_coverage",))

    anchors: tuple[BoundaryAnchor, ...] = ()
    for page in pages:
        try:
            lines, problem = _lines(source, page, resolver)
        except EvidenceError as error:
            code = "invalid_geometry" if str(error) == "invalid_geometry" else "invalid_evidence"
            return _failure(document, attempt, code, ("evidence_resolution_failed",), anchors)
        if problem:
            return _failure(document, attempt, "unclassifiable_document", (problem,), anchors)
        anchors += scanner(lines)

    types = {a.document_type for a in anchors if a.document_type is not None}
    numbers = {a.document_number for a in anchors if a.kind == "identity"}
    if len(types) > 1 or len(numbers) > 1:
        return _failure(
            document, attempt, "multiple_documents", ("distinct_type_or_number",), anchors
        )
    if not types or any(a.kind == "unresolved" for a in anchors):
        return _failure(
            document, attempt, "unclassifiable_document", ("unresolved_type_or_identity",), anchors
        )

    by_page = {
        p.page_number: tuple(a for a in anchors if a.evidence[0].page_number == p.page_number)
        for p in pages
    }
    pagination_complete = all(
        len(markers := [a for a in by_page[p.page_number] if a.kind == "pagination"]) == 1
        and (markers[0].page_index, markers[0].page_total) == (p.page_number, source.page_count)
        for p in pages
    )
    if any(a.kind == "pagination" for a in anchors) and not pagination_complete:
        return _failure(
            document, attempt, "unclassifiable_document", ("inconsistent_pagination",), anchors
        )
    links = []
    for page in pages:
        local = by_page[page.page_number]
        identities = tuple(a for a in local if a.kind == "identity")
        headings = tuple(a for a in local if a.kind == "type")
        relationship: Literal["identity", "pagination_continuation", "single_page_heading"]
        if identities:
            relationship = "identity"
        elif source.page_count == 1 and len(headings) == 1:
            relationship = "single_page_heading"
        elif pagination_complete and (
            headings or (page.page_number > 1 and any(a.kind == "continuation" for a in local))
        ):
            relationship = "pagination_continuation"
        else:
            return _failure(
                document,
                attempt,
                "unclassifiable_document",
                ("unresolved_page_relationship",),
                anchors,
            )
        links.append(
            BoundaryPageLink(
                page_number=page.page_number,
                relationship=relationship,
                evidence=tuple(ref for a in local for ref in a.evidence),
            )
        )
    return BoundaryDecision(
        policy_version=BOUNDARY_VERSION,
        document_type=next(iter(types)),
        document_number=next(iter(numbers)) if numbers else None,
        anchors=anchors,
        page_links=tuple(links),
        diagnostics=("observable_boundary_established",),
        failure=None,
    )


def check_document_boundary(
    source: SourceObject,
    document: Document,
    attempt: Attempt,
    observations: tuple[PageObservation, ...],
    *,
    policy: BoundaryPolicy = BOUNDARY_VERSION,
) -> BoundaryDecision:
    """Explicit opt-in policy; default v1 decisions and public callers are unchanged."""
    scanners = {
        BOUNDARY_VERSION: _scan,
        LABEL_PAIR_VERSION: _scan_label_pairs,
        VERTICAL_PAIR_VERSION: _scan_vertical_pairs,
        ROBUST_PAIR_VERSION: _scan_robust_pairs,
    }
    if policy not in scanners:
        raise BoundaryError("invalid_boundary_policy")
    result = _check_document_boundary(
        source,
        document,
        attempt,
        observations,
        scanners[policy],
    )
    return result.model_copy(update={"policy_version": policy})


# T015 is a separate pure rules stage. The T014 grammar/functions above remain unchanged.
RULES_VERSION: Final = "extract-native-rules-v2"
AUDITED_RULES_VERSION: Final = "extract-audited-ocr-rules-v1"
STACKED_RULES_VERSION: Final = "extract-stacked-native-rules-v1"
STACKED_OCR_RULES_VERSION: Final = "extract-audited-stacked-rules-v1"
ROBUST_RULES_VERSION: Final = "extract-stacked-rules-v2"
SWEDISH_INVOICE_RULES_VERSION: Final = "extract-swedish-invoice-rules-v1"
CoveragePurpose = Literal["field", "heading", "context", "table_header", "row"]
_SCALAR_HEADER_ROLES: tuple[Role, ...] = (
    "document_number",
    "document_date",
    "printed_subtotal",
    "printed_tax",
    "printed_total",
)
_HEADER_FIELD_ROLES: tuple[Role, ...] = ("vendor_name", "currency") + _SCALAR_HEADER_ROLES
_HEADER_ROLES: dict[str, Role] = {
    "vendor": "vendor_name",
    "supplier": "vendor_name",
    "date": "document_date",
    "document date": "document_date",
    "invoice date": "document_date",
    "quotation date": "document_date",
    "currency": "currency",
    "subtotal": "printed_subtotal",
    "sub-total": "printed_subtotal",
    "tax": "printed_tax",
    "vat": "printed_tax",
    "total": "printed_total",
    "grand total": "printed_total",
}
_FIELD_LINE = re.compile(
    r"(?P<label>vendor|supplier|(?:document |invoice |quotation )?date|currency|sub-?total|tax|vat|"
    r"(?:grand )?total)\s*:\s*(?P<value>.*)",
    re.I,
)
_TABLE_LINE = re.compile(
    r"(?P<description>Description)\s+(?P<quantity>Qty|Quantity)\s+"
    r"(?P<unit_price>Unit\s+Price)\s+(?P<printed_line_total>Amount|Line\s+Total)",
    re.I,
)
_CONTEXT_LINE = re.compile(r"(?:bill to|ship to|address|terms|notes)\s*:\s*\S.*", re.I)
_ROW_ROLES: tuple[Role, ...] = ("description", "quantity", "unit_price", "printed_line_total")
_MONEY_ROLES = frozenset(
    {"printed_subtotal", "printed_tax", "printed_total", "unit_price", "printed_line_total"}
)


class RulesMappingError(ValueError):
    """Safe fixed codes for bad caller inputs or unsupported observed structure."""

    def __init__(
        self,
        code: str,
        *,
        evidence: tuple[EvidenceReference, ...] = (),
        limit_name: str | None = None,
        configured_limit: int | None = None,
        observed_value: int | None = None,
    ) -> None:
        super().__init__(code)
        self.evidence = evidence
        self.limit_name = limit_name
        self.configured_limit = configured_limit
        self.observed_value = observed_value


class RulesCoverage(StrictRecord):
    observation_id: UUID
    page_number: PageNumber
    region_id: UUID
    token_ids: tuple[UUID, ...]
    purpose: CoveragePurpose


class RulesProposal(StrictRecord):
    vendor_name: VendorField
    document_number: DocumentNumberField
    document_date: DocumentDateField
    currency: CurrencyField
    line_items: tuple[LineItem, ...]
    printed_subtotal: MoneyField
    printed_tax: MoneyField
    printed_total: MoneyField

    def fields(self) -> tuple[FieldProposal, ...]:
        return (
            self.vendor_name,
            self.document_number,
            self.document_date,
            self.currency,
            self.printed_subtotal,
            self.printed_tax,
            self.printed_total,
        ) + tuple(
            field
            for row in self.line_items
            for field in (row.description, row.quantity, row.unit_price, row.printed_line_total)
        )


class RulesMappingResult(StrictRecord):
    rules_version: Literal[
        "extract-native-rules-v1",
        "extract-native-rules-v2",
        "extract-audited-ocr-rules-v1",
        "extract-stacked-native-rules-v1",
        "extract-audited-stacked-rules-v1",
        "extract-stacked-rules-v2",
        "extract-swedish-invoice-rules-v1",
        "extract-document-llm-v1",
    ]
    configuration_sha256: Sha256
    pipeline_id: Sha256
    source_sha256: Sha256
    document_id: UUID
    attempt_id: UUID
    boundary: BoundaryDecision
    proposal: RulesProposal | None
    coverage: tuple[RulesCoverage, ...]
    findings: tuple[Finding, ...]
    failure: Failure | None

    @property
    def mapped(self) -> bool:
        return self.failure is None and self.proposal is not None


@dataclass(frozen=True)
class _Band:
    segments: tuple[_Line, ...]

    @property
    def line(self) -> _Line:
        return _Line(tuple(piece for segment in self.segments for piece in segment.pieces))


def _rule_bands(lines: tuple[_Line, ...]) -> tuple[_Band, ...]:
    bands: list[list[_Line]] = []
    for line in lines:
        piece = line.pieces[0]
        first = bands[-1][0].pieces[0] if bands else None
        if first is None or abs(piece.center - first.center) > min(piece.height, first.height) / 2:
            bands.append([line])
        else:
            bands[-1].append(line)
    return tuple(_Band(tuple(band)) for band in bands)


def _rule_text(line: _Line) -> str:
    # Keep internal source whitespace for exact slicing; only inter-region joins are synthetic.
    return " ".join(p.text for p in line.pieces)


def _rule_slice(
    line: _Line,
    start: int,
    end: int,
    resolver: EvidenceResolver,
    token_index: dict[UUID, TextToken],
) -> tuple[ResolvedEvidence, ...]:
    sources = []
    cursor = 0
    for piece in line.pieces:
        left, right = max(start, cursor), min(end, cursor + len(piece.text))
        if left < right:
            reference = piece.reference
            assert reference.raw_span is not None
            raw_start = reference.raw_span.start + left - cursor
            raw_end = reference.raw_span.start + right - cursor
            # Whitespace-only overlap is not a printed value or a fabricated fragment.
            fragment = piece.text[left - cursor : right - cursor]
            if fragment.strip():
                trimmed = len(fragment) - len(fragment.lstrip())
                raw_start += trimmed
                raw_end -= len(fragment) - len(fragment.rstrip())
                tokens = tuple(
                    t.token_id
                    for identity in reference.token_ids
                    for t in (token_index[identity],)
                    if t.region_id == reference.region_id
                    and t.raw_span.end > raw_start
                    and t.raw_span.start < raw_end
                )
                ref = reference.model_copy(
                    update={"raw_span": RawSpan(start=raw_start, end=raw_end), "token_ids": tokens}
                )
                sources.append(resolver.resolve(ref))
        cursor += len(piece.text) + 1
    return tuple(sources)


def _metadata(line: _Line) -> tuple[Role | None, tuple[int, int] | None, CoveragePurpose] | None:
    text = _rule_text(line)
    for grammar in (_TYPED_NUMBER, _BARE_NUMBER, _GENERIC_NUMBER):
        match = grammar.fullmatch(text)
        if match and (grammar is not _BARE_NUMBER or any(c.isdigit() for c in match["number"])):
            return "document_number", match.span("number"), "field"
    match = _FIELD_LINE.fullmatch(text)
    if match:
        return _HEADER_ROLES[match["label"].lower()], match.span("value"), "field"
    if (
        _HEADING.fullmatch(text)
        or _PAGE.fullmatch(text)
        or text.lower() in {"continued", "continued from previous page"}
    ):
        return None, None, "heading"
    if _CONTEXT_LINE.fullmatch(text):
        return None, None, "context"
    return None


# Stacked-v1 association is opt-in; the legacy metadata grammar stays frozen.
_Metadata = tuple[Role | None, tuple[int, int] | None, CoveragePurpose]
_EMPTY_NUMBER = re.compile(rf"(?:(?:document\s+)?{_LABEL})\s*:?", re.I)
_STACKED_INLINE = re.compile(
    r"(?P<label>vendor|supplier|(?:document |invoice |quotation )?date|currency|sub-?total|tax|vat|"
    r"(?:grand )?total)\s+(?P<value>\S.*)",
    re.I,
)
_CONTEXT_PROSE = re.compile(r"[A-Za-z][A-Za-z ,.'()\-]*")
_FIELD_WORD = re.compile(
    r"\b(?:vendor|supplier|date|currency|number|invoice|quotation|quote|subtotal|total|tax|vat|"
    r"quantity|price|amount|discount|balance|charge|payment)\b",
    re.I,
)


def _line_key(line: _Line) -> tuple[UUID, ...]:
    return tuple(p.reference.region_id for p in line.pieces)


def _empty_role(line: _Line) -> Role | None:
    text = _rule_text(line).strip().rstrip(":").strip()
    if _EMPTY_NUMBER.fullmatch(text):
        return "document_number"
    return _HEADER_ROLES.get(text.lower())


def _inline_metadata(line: _Line) -> _Metadata | None:
    known = _metadata(line)
    if known is not None:
        if known[1] is not None and known[1][0] == known[1][1]:
            return None  # An empty label needs a real source value, never an invented one.
        return known
    match = _STACKED_INLINE.fullmatch(_rule_text(line))
    if match:
        return _HEADER_ROLES[match["label"].lower()], match.span("value"), "field"
    return None


def _stacked_metadata(
    lines: tuple[_Line, ...], page: PageObservation, *, robust: bool = False
) -> tuple[dict[tuple[UUID, ...], _Metadata], tuple[Finding, ...]]:
    """Associate source lines without editing text, regions, tokens, or trusted geometry.

    Bounds are relative to actual text heights. Neither normalization nor a corpus expectation
    breaks a geometric tie. Every accepted non-field interpretation has inspectable coverage.
    """
    metadata = {
        _line_key(line): meta for line in lines if (meta := _inline_metadata(line)) is not None
    }
    findings: list[Finding] = []
    labels = [(line, role) for line in lines if (role := _empty_role(line)) is not None]
    table_keys = {
        _line_key(segment)
        for band in _rule_bands(lines)
        if _TABLE_LINE.fullmatch(_rule_text(band.line))
        for segment in band.segments
    }
    label_keys = {_line_key(line) for line, _ in labels}
    claimed: set[tuple[UUID, ...]] = set()
    original_keys = set(metadata)

    def finding(code: str, refs: tuple[EvidenceReference, ...], role: Role | None) -> None:
        findings.append(
            Finding(
                code=code,
                severity="info" if code == "stacked_field_association" else "warning",
                field_paths=(role,) if role is not None else (),
                page_numbers=(page.page_number,),
                evidence=refs,
                explanation={
                    "stacked_field_association": (
                        "Field role is associated with explicit printed label geometry."
                    ),
                    "inferred_supplier_heading": (
                        "Supplier role is inferred from a unique heading; inspect its source."
                    ),
                    "unmapped_source_context": (
                        "Non-field prose is retained as context; its meaning is not validated."
                    ),
                }[code],
            )
        )

    for label, role in labels:
        candidates = []
        a = label.pieces[0]
        for value in lines:
            key = _line_key(value)
            if key in label_keys or key in table_keys or key in original_keys:
                continue
            b = value.pieces[0]
            height = max(a.height, b.height)
            same_baseline = all(
                abs(p.center - a.center) <= min(p.height, a.height) / 2 for p in value.pieces
            )
            right = same_baseline and 0 <= b.left - label.pieces[-1].right <= 12 * height
            below = (-min(a.height, b.height) / 4 if robust else 0) <= b.top - max(
                p.bottom for p in label.pieces
            ) <= 3 * height and abs(b.left - a.left) <= 2 * height
            if (
                robust
                and below
                and any(
                    other is not label
                    and a.bottom <= other.pieces[0].top < b.top
                    and abs(other.pieces[0].left - a.left) <= 2 * height
                    for other, _ in labels
                )
            ):
                below = False
            if right or below:
                candidates.append(value)
        if robust and not candidates and role in _MONEY_ROLES:
            metadata[_line_key(label)] = (role, (0, len(_rule_text(label))), "field")
            findings.append(
                Finding(
                    code="unreadable_labelled_value",
                    severity="warning",
                    field_paths=(role,),
                    page_numbers=(page.page_number,),
                    evidence=label.evidence,
                    explanation=(
                        "Printed monetary label is present, but no uniquely associated "
                        "value was acquired; no value is inferred."
                    ),
                )
            )
            continue
        if len(candidates) != 1:
            raise RulesMappingError(
                "ambiguous_field_pair" if candidates else "unresolved_field_value",
                evidence=label.evidence + tuple(r for c in candidates for r in c.evidence),
            )
        value = candidates[0]
        key = _line_key(value)
        if key in claimed:
            raise RulesMappingError(
                "ambiguous_field_pair", evidence=label.evidence + value.evidence
            )
        claimed.add(key)
        metadata[_line_key(label)] = (None, None, "context")
        metadata[key] = (role, (0, len(_rule_text(value))), "field")
        finding("stacked_field_association", label.evidence + value.evidence, role)

    if robust and page.geometry is not None:
        for line in lines:
            if re.fullmatch(r"table continues on (?:the )?next page\.?", line.text, re.I):
                pagination_matches = [
                    m for candidate in lines if (m := _PAGE.fullmatch(candidate.text))
                ]
                if len(pagination_matches) == 1 and str(page.page_number) in pagination_matches[
                    0
                ].group(0):
                    metadata[_line_key(line)] = (None, None, "context")
        for band in _rule_bands(lines):
            markers = [segment for segment in band.segments if _PAGE.fullmatch(segment.text)]
            if (
                len(markers) != 1
                or min(p.top for p in markers[0].pieces) < 0.9 * page.geometry.bitmap_height
            ):
                continue
            for segment in band.segments:
                if (
                    _line_key(segment) not in metadata
                    and _CONTEXT_PROSE.fullmatch(segment.text)
                    and len(segment.text.split()) >= 3
                    and not _FIELD_WORD.search(segment.text)
                ):
                    metadata[_line_key(segment)] = (None, None, "context")
                    finding("unmapped_source_context", segment.evidence, None)

    # A repeated supplier may occur on each page, but must be unique on that page.
    # A label/value line, table cell or unknown body line cannot be selected as a supplier.
    first_field = min(
        (
            p.top
            for line in lines
            if _line_key(line) in metadata and metadata[_line_key(line)][2] == "field"
            for p in line.pieces
        ),
        default=float("inf"),
    )
    # Empty labels are context after association, but still bound the heading area.
    first_field = (
        min(first_field, *(line.pieces[0].top for line, _ in labels)) if labels else first_field
    )
    headings = [line for line in lines if _HEADING.fullmatch(line.text)]
    supplier_candidates = [
        line
        for line in lines
        if _line_key(line) not in metadata
        and _line_key(line) not in table_keys
        and max(p.bottom for p in line.pieces) <= first_field
    ]
    if supplier_candidates:
        if len(supplier_candidates) != 1:
            raise RulesMappingError(
                "ambiguous_supplier_heading",
                evidence=tuple(r for line in supplier_candidates for r in line.evidence),
            )
        supplier = supplier_candidates[0]
        text = _rule_text(supplier)
        if (
            len(headings) == 1
            and len(text.split()) >= 2
            and _CONTEXT_PROSE.fullmatch(text)
            and not _FIELD_WORD.search(text)
            and abs(supplier.pieces[0].center - headings[0].pieces[0].center)
            <= 4 * max(supplier.pieces[0].height, headings[0].pieces[0].height)
            and not any(meta[0] == "vendor_name" for meta in metadata.values())
        ):
            metadata[_line_key(supplier)] = ("vendor_name", (0, len(text)), "field")
            finding("inferred_supplier_heading", supplier.evidence, "vendor_name")

    total_bottom = max(
        (
            max(p.bottom for p in line.pieces)
            for line in lines
            if metadata.get(_line_key(line), (None, None, "context"))[0] == "printed_total"
        ),
        default=float("inf"),
    )
    for line in lines:
        key, text = _line_key(line), _rule_text(line)
        if (
            key not in metadata
            and key not in table_keys
            and line.pieces[0].top > total_bottom
            and len(text.split()) >= 3
            and _CONTEXT_PROSE.fullmatch(text)
            and not _FIELD_WORD.search(text)
        ):
            metadata[key] = (None, None, "context")
            finding("unmapped_source_context", line.evidence, None)
    return metadata, tuple(findings)


def _columns(
    line: _Line,
    match: re.Match[str],
    resolver: EvidenceResolver,
    page: PageObservation,
    token_index: dict[UUID, TextToken],
) -> tuple[float, ...]:
    groups = [_rule_slice(line, *match.span(role), resolver, token_index) for role in _ROW_ROLES]
    memberships = [set(s.reference.region_id for s in group) for group in groups]
    if any(not group for group in groups) or any(
        memberships[i] & memberships[j] for i in range(4) for j in range(i + 1, 4)
    ):
        raise RulesMappingError("unsupported_column_geometry", evidence=line.evidence)
    boxes = {p.reference.region_id: p for p in line.pieces}
    edges = [
        (
            min(boxes[s.reference.region_id].left for s in group),
            max(boxes[s.reference.region_id].right for s in group),
        )
        for group in groups
    ]
    if any(a[1] >= b[0] for a, b in zip(edges[:-1], edges[1:], strict=True)):
        raise RulesMappingError("unresolved_column_boundary", evidence=line.evidence)
    assert page.geometry is not None
    return (
        (0.0,)
        + tuple((a[1] + b[0]) / 2 for a, b in zip(edges[:-1], edges[1:], strict=True))
        + (float(page.geometry.bitmap_width),)
    )


def _row_sources(
    line: _Line, columns: tuple[float, ...], resolver: EvidenceResolver
) -> dict[Role, tuple[ResolvedEvidence, ...]]:
    cells: dict[Role, list[ResolvedEvidence]] = {role: [] for role in _ROW_ROLES}
    for piece in line.pieces:
        destinations = [
            i for i in range(4) if columns[i] <= piece.left and piece.right <= columns[i + 1]
        ]
        if len(destinations) != 1:
            raise RulesMappingError("unresolved_column_boundary", evidence=line.evidence)
        cells[_ROW_ROLES[destinations[0]]].append(resolver.resolve(piece.reference))
    if any(len(cells[role]) > 1 for role in _ROW_ROLES[1:]):
        raise RulesMappingError("unsupported_split_value", evidence=line.evidence)
    return {role: tuple(sources) for role, sources in cells.items()}


def _corrupt(sources: tuple[ResolvedEvidence, ...]) -> bool:
    return any("\ufffd" in (s.raw_text or "") or "(cid:" in (s.raw_text or "") for s in sources)


def _occluded_numeric(sources: tuple[ResolvedEvidence, ...]) -> bool:
    """OCR hatch-mask glyphs indicate a printed but unreadable number, not a value."""
    return len(sources) == 1 and bool(
        (text := (sources[0].raw_text or "").strip())
        and text.count("|") >= 2
        and re.fullmatch(r"[|Il1]+", text)
    )


def _bound(size: int, maximum: int, name: str, code: str = "original_text_limit_exceeded") -> None:
    if size > maximum:
        raise RulesMappingError(
            code, limit_name=name, configured_limit=maximum, observed_value=size
        )


_Cells = dict[Role, tuple[ResolvedEvidence, ...]]


@dataclass
class _RowAssembly:
    """One pending description-only band, framed explicitly across one page boundary.

    This uses printed structure, never equal values, to join source fragments. Physical bands
    keep independent coverage; the logical row contains their original references, not a box.
    """

    maximum: int
    rows: list[tuple[_Line, _Cells]] = dataclass_field(default_factory=list)
    pending: tuple[_Line, _Cells] | None = None
    closed: bool = False
    opened: bool = False
    header_seen: bool = False

    def _fail(self, line: _Line | None = None) -> None:
        refs = self.pending[0].evidence if self.pending is not None else ()
        if line is not None:
            refs += tuple(r for r in line.evidence if r not in refs)
        raise RulesMappingError("unresolved_row_boundary", evidence=refs)

    @property
    def pending_page(self) -> int:
        assert self.pending is not None
        return self.pending[0].evidence[0].page_number

    def table_header(self, line: _Line, page: int) -> None:
        if self.pending is not None:
            if page != self.pending_page + 1 or not self.opened or self.header_seen:
                self._fail(line)
            self.header_seen = True

    def metadata(self, line: _Line, page: int, role: Role | None) -> None:
        if self.pending is None:
            return
        text = _rule_text(line).lower()
        framing = role == "document_number" or bool(
            _HEADING.fullmatch(text) or _PAGE.fullmatch(text)
        )
        if page == self.pending_page:
            if not self.closed:
                if text != "continued":
                    self._fail(line)
                self.closed = True
            elif not framing:
                self._fail(line)
        elif page == self.pending_page + 1:
            if text == "continued from previous page" and not self.opened and not self.header_seen:
                self.opened = True
            elif not framing:
                self._fail(line)
        else:
            self._fail(line)

    def row(self, line: _Line, cells: _Cells, page: int) -> None:
        numeric = any(cells[role] for role in _ROW_ROLES[1:])
        if self.pending is not None:
            if (
                page != self.pending_page + 1
                or not self.closed
                or not self.opened
                or not self.header_seen
                or not numeric
            ):
                self._fail(line)
            prior, prior_cells = self.pending
            cells = {**cells, "description": prior_cells["description"] + cells["description"]}
            line = _Line(prior.pieces + line.pieces)
            self.pending = None
        else:
            if not cells["description"]:
                self._fail(line)
            _bound(len(self.rows) + 1, self.maximum, "max_document_rows", "row_limit_exceeded")
            if not numeric:
                self.pending = (line, cells)
                self.closed = self.opened = self.header_seen = False
                return
        self.rows.append((line, cells))

    def end_page(self, page: int) -> None:
        if self.pending is not None and (page != self.pending_page or not self.closed):
            self._fail()

    def finish(self) -> list[tuple[_Line, _Cells]]:
        if self.pending is not None:
            self._fail()
        return self.rows


@dataclass(frozen=True)
class RulesMapper:
    """Frozen snapshot mapping; audited entry rechecks local review files before mapping."""

    profile: ProcessingProfile
    audit: AuditAuthorization | None = None
    native_layout: Literal["legacy", "stacked-v1", "stacked-v2"] = "legacy"
    _normalizer: Normalizer = dataclass_field(init=False, repr=False)

    def __post_init__(self) -> None:
        try:
            selected = ProcessingProfile.model_validate(self.profile)
            if selected.mode != "rules" or self.native_layout not in {
                "legacy",
                "stacked-v1",
                "stacked-v2",
            }:
                raise RulesMappingError("invalid_rules_profile")
            object.__setattr__(self, "profile", selected)
            object.__setattr__(
                self, "_normalizer", Normalizer(selected.conventions, selected.limits)
            )
        except (ValueError, TypeError):
            raise RulesMappingError("invalid_rules_profile") from None
        self._check_audit()

    def _check_audit(self) -> None:
        if self.audit is not None:
            try:
                verify_audit(self.audit, self.profile)
            except AuditGateError:
                raise RulesMappingError("audit_gate_rejected") from None

    @property
    def rules_version(
        self,
    ) -> Literal[
        "extract-native-rules-v2",
        "extract-audited-ocr-rules-v1",
        "extract-stacked-native-rules-v1",
        "extract-audited-stacked-rules-v1",
        "extract-stacked-rules-v2",
    ]:
        if self.native_layout == "stacked-v2":
            return ROBUST_RULES_VERSION
        if self.native_layout != "legacy":
            return STACKED_OCR_RULES_VERSION if self.audit is not None else STACKED_RULES_VERSION
        return AUDITED_RULES_VERSION if self.audit is not None else RULES_VERSION

    def _text(
        self,
        role: Literal["vendor_name", "description"],
        occurrences: tuple[tuple[ResolvedEvidence, ...], ...],
        path: str,
    ) -> tuple[FieldProposal, tuple[Finding, ...]]:
        if not occurrences:
            return self._normalizer.normalize(role, (), coverage_complete=True).field, ()
        sources = tuple(s for group in occurrences for s in group)
        refs = tuple(s.reference for s in sources)
        raw = "\n".join(s.raw_text or "" for s in sources)
        parsed = [
            self._normalizer.normalize(role, (s,), unreadable=_corrupt((s,))).field for s in sources
        ]
        values, cursor = [], 0
        for group in occurrences:
            parts = parsed[cursor : cursor + len(group)]
            values.append(" ".join(p.value or "" for p in parts))
            cursor += len(group)
        unreadable = any(p.status == "unreadable" for p in parsed)
        status: Literal["extracted", "ambiguous", "unreadable"] = (
            "unreadable" if unreadable else "extracted" if len(set(values)) == 1 else "ambiguous"
        )
        maximum = (
            self.profile.limits.max_vendor_characters
            if role == "vendor_name"
            else self.profile.limits.max_description_characters
        )
        _bound(len(raw), self.profile.limits.max_raw_text_characters, "max_raw_text_characters")
        if status == "extracted":
            _bound(
                max(len(raw), max(map(len, values))),
                maximum,
                "max_vendor_characters" if role == "vendor_name" else "max_description_characters",
            )
        field_class = VendorField if role == "vendor_name" else DescriptionField
        result = field_class(
            value=values[0] if status == "extracted" else None,
            status=status,
            raw_text=raw,
            evidence=refs,
            normalization_rule=f"{self.rules_version}/text-fragments/"
            f"{canonical_sha256(self.profile.conventions)}/{canonical_sha256(self.profile.limits)}",
        )
        findings = (
            ()
            if status == "extracted"
            else (
                Finding(
                    code="source_unreadable" if unreadable else "conflicting_occurrences",
                    severity="warning",
                    field_paths=(path,),
                    page_numbers=tuple(sorted({r.page_number for r in refs})),
                    evidence=refs,
                    explanation="Observed text remains unresolved; source references are retained.",
                ),
            )
        )
        return result, findings

    def map(
        self,
        source: SourceObject,
        document: Document,
        attempt: Attempt,
        observations: tuple[PageObservation, ...],
    ) -> RulesMappingResult:
        self._check_audit()
        try:
            source, document, attempt = (
                SourceObject.model_validate(source),
                Document.model_validate(document),
                Attempt.model_validate(attempt),
            )
            resolver = EvidenceResolver(source, document, attempt, observations)
            pages = tuple(sorted(observations, key=lambda p: p.page_number))
            if (
                self.native_layout == "stacked-v2"
                and pages
                and any(
                    (region.text or "").strip().casefold() == "faktura"
                    for region in pages[0].regions
                )
            ):
                return _map_swedish_invoice(self, source, document, attempt, pages, resolver)
            boundary = check_document_boundary(
                source,
                document,
                attempt,
                observations,
                policy=ROBUST_PAIR_VERSION
                if self.native_layout == "stacked-v2"
                else VERTICAL_PAIR_VERSION
                if self.native_layout != "legacy"
                else BOUNDARY_VERSION,
            )
        except (ValueError, TypeError):
            raise RulesMappingError("invalid_evidence") from None
        if (
            self.audit is not None
            and audit_identity(self.audit) not in attempt.version_manifest.identities
        ):
            raise RulesMappingError("audit_manifest_mismatch")
        if (
            attempt.profile_id != self.profile.profile_id
            or attempt.configuration_sha256 != self.profile.configuration_sha256
        ):
            raise RulesMappingError("configuration_mismatch")
        coverage: list[RulesCoverage] = []
        findings: list[Finding] = []

        def finish(proposal: RulesProposal | None, failure: Failure | None) -> RulesMappingResult:
            return RulesMappingResult(
                rules_version=self.rules_version,
                configuration_sha256=self.profile.configuration_sha256,
                pipeline_id=attempt.version_manifest.pipeline_id,
                source_sha256=source.content_sha256,
                document_id=document.document_id,
                attempt_id=attempt.attempt_id,
                boundary=boundary,
                proposal=proposal,
                coverage=tuple(coverage),
                findings=tuple(findings),
                failure=failure,
            )

        if boundary.failure is not None:
            return finish(None, boundary.failure)
        limits = self.profile.limits
        occurrences: dict[Role, list[tuple[ResolvedEvidence, ...]]] = {
            role: [] for role in _HEADER_FIELD_ROLES
        }
        assembly = _RowAssembly(limits.max_document_rows)
        try:
            _bound(source.page_count, limits.max_pages, "max_pages", "mapping_limit_exceeded")
            for page in pages:
                if page.method != "native" and not (
                    self.audit is not None and page.method == self.profile.ocr.engine == "paddleocr"
                ):
                    raise RulesMappingError("unsupported_observation_method")
                _bound(
                    max(len(page.text or ""), sum(len(r.text or "") for r in page.regions)),
                    limits.max_page_characters,
                    "max_page_characters",
                    "mapping_limit_exceeded",
                )
                _bound(
                    len(page.regions),
                    limits.max_page_regions,
                    "max_page_regions",
                    "mapping_limit_exceeded",
                )
                _bound(
                    len(page.tokens),
                    limits.max_page_tokens,
                    "max_page_tokens",
                    "mapping_limit_exceeded",
                )
                lines, problem = _lines(source, page, resolver)
                if problem:
                    raise RulesMappingError(problem)
                overrides: dict[tuple[UUID, ...], _Metadata] = {}
                if self.native_layout != "legacy":
                    overrides, associations = _stacked_metadata(
                        lines, page, robust=self.native_layout == "stacked-v2"
                    )
                    findings.extend(associations)
                token_index = {t.token_id: t for t in page.tokens}
                tokens_by_region: dict[UUID, list[UUID]] = {r.region_id: [] for r in page.regions}
                for token in page.tokens:
                    tokens_by_region[token.region_id].append(token.token_id)
                columns: tuple[float, ...] | None = None
                for band in _rule_bands(lines):
                    line = band.line
                    table = _TABLE_LINE.fullmatch(_rule_text(line))
                    classified: list[tuple[_Line, CoveragePurpose]]
                    if table:
                        columns = _columns(line, table, resolver, page, token_index)
                        assembly.table_header(line, page.page_number)
                        classified = [(line, "table_header")]
                    else:
                        metadata = [
                            overrides.get(_line_key(segment), _metadata(segment))
                            for segment in band.segments
                        ]
                        if columns is not None and (
                            any(m is None for m in metadata)
                            or (len(band.segments) > 1 and self.native_layout == "legacy")
                        ):
                            assembly.row(
                                line, _row_sources(line, columns, resolver), page.page_number
                            )
                            classified = [(line, "row")]
                        else:
                            classified = []
                            for segment, meta in zip(band.segments, metadata, strict=True):
                                if meta is None:
                                    assembly.metadata(segment, page.page_number, None)
                                    raise RulesMappingError(
                                        "unsupported_content", evidence=segment.evidence
                                    )
                                field_role, span, category = meta
                                assembly.metadata(segment, page.page_number, field_role)
                                if field_role is not None and span is not None:
                                    selected = _rule_slice(segment, *span, resolver, token_index)
                                    if not selected:
                                        raise RulesMappingError(
                                            "unresolved_field_value", evidence=segment.evidence
                                        )
                                    if field_role != "vendor_name" and len(selected) != 1:
                                        raise RulesMappingError(
                                            "unsupported_split_value", evidence=segment.evidence
                                        )
                                    occurrences[field_role].append(selected)
                                    if field_role in {
                                        "printed_subtotal",
                                        "printed_tax",
                                        "printed_total",
                                    }:
                                        columns = None
                                classified.append((segment, category))
                    for selected_line, purpose in classified:
                        for piece in selected_line.pieces:
                            ref = piece.reference
                            coverage.append(
                                RulesCoverage(
                                    observation_id=ref.observation_id,
                                    page_number=ref.page_number,
                                    region_id=ref.region_id,
                                    token_ids=tuple(tokens_by_region[ref.region_id]),
                                    purpose=purpose,
                                )
                            )
                assembly.end_page(page.page_number)
            raw_rows = assembly.finish()
            if Counter(c.region_id for c in coverage) != Counter(
                {r.region_id: 1 for p in pages for r in p.regions}
            ):
                raise RulesMappingError("incomplete_mapping_coverage")
            currency_sources = tuple(s for group in occurrences["currency"] for s in group)
            currency = self._normalizer.normalize(
                "currency",
                currency_sources,
                coverage_complete=True,
                unreadable=_corrupt(currency_sources),
            )
            fields: dict[str, FieldProposal] = {"currency": currency.field}
            findings.extend(currency.findings)
            fields["vendor_name"], text_findings = self._text(
                "vendor_name", tuple(occurrences["vendor_name"]), "vendor_name"
            )
            findings.extend(text_findings)
            for role in _SCALAR_HEADER_ROLES:
                values = tuple(s for group in occurrences[role] for s in group)
                normalized = self._normalizer.normalize(
                    role,
                    values,
                    coverage_complete=True,
                    unreadable=_corrupt(values)
                    or (
                        self.native_layout == "stacked-v2"
                        and role in _MONEY_ROLES
                        and _occluded_numeric(values)
                    )
                    or any(
                        f.code == "unreadable_labelled_value" and role in f.field_paths
                        for f in findings
                    ),
                    currency=currency if role in _MONEY_ROLES else None,
                )
                fields[role] = normalized.field
                findings.extend(normalized.findings)
            rows = []
            for ordinal, (line, cells) in enumerate(raw_rows):
                description, text_findings = self._text(
                    "description", (cells["description"],), f"line_items[{ordinal}].description"
                )
                findings.extend(text_findings)
                row_fields: dict[str, FieldProposal] = {"description": description}
                for role in _ROW_ROLES[1:]:
                    normalized = self._normalizer.normalize(
                        role,
                        cells[role],
                        coverage_complete=True,
                        unreadable=_corrupt(cells[role]),
                        currency=currency if role in _MONEY_ROLES else None,
                    )
                    row_fields[role] = normalized.field
                    findings.extend(
                        f.model_copy(update={"field_paths": (f"line_items[{ordinal}].{role}",)})
                        for f in normalized.findings
                    )
                anchors = "/".join(
                    f"{r.observation_id}:{r.region_id}:{r.raw_span}" for r in line.evidence
                )
                rows.append(
                    LineItem.model_validate(
                        dict(
                            row_id=uuid5(
                                attempt.attempt_id, f"{self.rules_version}/{ordinal}/{anchors}"
                            ),
                            source_order=ordinal,
                            page_numbers=tuple(sorted({r.page_number for r in line.evidence})),
                            evidence=line.evidence,
                            **{name: value.model_dump() for name, value in row_fields.items()},
                        )
                    )
                )
            proposal = RulesProposal.model_validate(
                dict(
                    line_items=tuple(rows),
                    **{name: value.model_dump() for name, value in fields.items()},
                )
            )
            return finish(proposal, None)
        except NormalizationError as error:
            problem_error = RulesMappingError(
                str(error),
                limit_name=error.limit_name,
                configured_limit=error.configured_limit,
                observed_value=error.observed_value,
            )
        except RulesMappingError as error:
            problem_error = error
        except (ValueError, TypeError, AssertionError):
            problem_error = RulesMappingError("invalid_mapping_output")
        refs = problem_error.evidence
        findings.append(
            Finding(
                code=str(problem_error),
                severity="error",
                field_paths=(),
                page_numbers=tuple(sorted({r.page_number for r in refs})),
                evidence=refs,
                explanation="Native rules mapping could not resolve all required source structure.",
            )
        )
        failure = Failure(
            code=str(problem_error),
            message="Native rules mapping failed; inspect its diagnostics.",
            stage="rules_mapping",
            document_id=document.document_id,
            attempt_id=attempt.attempt_id,
            page_number=refs[0].page_number if refs else None,
            unit_id=None,
            limit_name=problem_error.limit_name,
            configured_limit=problem_error.configured_limit,
            observed_value=problem_error.observed_value,
            retryable=False,
        )
        return finish(None, failure)


def declarations_sha256(declarations: tuple[UnitDeclaration, ...]) -> str:
    """Bind exact ordered source groups/context/roles before any provider answer."""
    return sha(encoded([d.model_dump(mode="json") for d in declarations]))


def freeze_mapping_units(
    source: SourceObject,
    document: Document,
    attempt: Attempt,
    observations: tuple[PageObservation, ...],
    declarations: tuple[UnitDeclaration, ...],
    profile: ProcessingProfile,
) -> MappingPlan:
    """Freeze host-declared complete groups; no layout inference, call, merge or publication.

    Observed region tuple order is authoritative. A table declaration's groups are indivisible
    source row groups, supplied before any provider response. No data-dependent repartitioning
    or token-count estimation happens here; prepare_request records full prompt budget checks.
    """
    try:
        source = SourceObject.model_validate_json(source.model_dump_json())
        document = Document.model_validate_json(document.model_dump_json())
        attempt = Attempt.model_validate_json(attempt.model_dump_json())
        profile = ProcessingProfile.model_validate_json(profile.model_dump_json())
        if not isinstance(observations, tuple) or not isinstance(declarations, tuple):
            raise ValueError("snapshot")
        observations = tuple(
            PageObservation.model_validate_json(p.model_dump_json()) for p in observations
        )
        declarations = tuple(
            UnitDeclaration.model_validate_json(d.model_dump_json()) for d in declarations
        )
        if (
            profile.mode != "model"
            or attempt.profile_id != profile.profile_id
            or attempt.configuration_sha256 != profile.configuration_sha256
            or attempt.state not in {"created", "running"}
            or tuple(p.page_number for p in observations) != tuple(range(1, source.page_count + 1))
            or not declarations
            or any(p.state != "observed" or not p.regions for p in observations)
        ):
            raise ValueError("snapshot")
        profile.limits.require_source_fit(
            byte_count=source.byte_count, page_count=source.page_count
        )
        resolver = EvidenceResolver(source, document, attempt, observations)
        region_index = {}
        token_index = {}
        region_tokens: dict[UUID, list[TextToken]] = {}
        order = []
        token_order: dict[UUID, int] = {}
        for page in observations:
            if (
                len(page.text or "") > profile.limits.max_page_characters
                or sum(len(r.text or "") for r in page.regions) > profile.limits.max_page_characters
                or len(page.regions) > profile.limits.max_page_regions
                or len(page.tokens) > profile.limits.max_page_tokens
                or page.geometry is None
            ):
                raise ValueError("limits")
            profile.limits.require_render_fit(
                width=page.geometry.bitmap_width, height=page.geometry.bitmap_height
            )
            for token in page.tokens:
                token_index[token.token_id] = (page, token)
                token_order[token.token_id] = len(token_order)
                region_tokens.setdefault(token.region_id, []).append(token)
            for region in page.regions:
                assert page.method is not None
                resolver.resolve(
                    EvidenceReference(
                        document_sha256=source.content_sha256,
                        attempt_id=attempt.attempt_id,
                        observation_id=page.observation_id,
                        page_number=page.page_number,
                        region_id=region.region_id,
                        token_ids=(),
                        raw_span=None,
                        method=page.method,
                        unit_id=None,
                        call_id=None,
                    )
                )
                region_index[region.region_id] = (page, region)
                order.append(region.region_id)
        assigned = [rid for d in declarations for group in d.groups for rid in group]
        if (
            assigned != order
            or sum(len(d.groups) for d in declarations if d.kind == "table")
            > profile.limits.max_document_rows
        ):
            raise ValueError("coverage")
        observation_hashes = tuple(canonical_sha256(p) for p in observations)
        frozen = []
        for ordinal, d in enumerate(declarations):
            primary_ids = tuple(rid for group in d.groups for rid in group)
            if any(region_index[rid][0].page_number != d.primary_page for rid in primary_ids):
                raise ValueError("page")
            primary_tokens = tuple(
                sorted(
                    (t.token_id for rid in primary_ids for t in region_tokens.get(rid, ())),
                    key=token_order.__getitem__,
                )
            )
            if (
                any(tid not in token_index for tid in d.context_token_ids)
                or set(primary_tokens) & set(d.context_token_ids)
                or tuple(token_order[tid] for tid in d.context_token_ids)
                != tuple(sorted(token_order[tid] for tid in d.context_token_ids))
                or any(
                    abs(token_index[tid][0].page_number - d.primary_page) > 1
                    for tid in d.context_token_ids
                )
            ):
                raise ValueError("context")
            evidence: list[FrozenEvidence] = []
            for rid in primary_ids:
                page, region = region_index[rid]
                tokens = tuple(t.token_id for t in region_tokens.get(rid, ()))
                evidence.append(
                    FrozenEvidence(
                        handle=f"e{len(evidence)}",
                        primary=True,
                        observation_id=page.observation_id,
                        page_number=page.page_number,
                        region_id=rid,
                        token_ids=tokens,
                        start=0 if region.text is not None else None,
                        end=len(region.text) if region.text is not None else None,
                        text=region.text,
                    )
                )
            for tid in d.context_token_ids:
                page, token = token_index[tid]
                evidence.append(
                    FrozenEvidence(
                        handle=f"e{len(evidence)}",
                        primary=False,
                        observation_id=page.observation_id,
                        page_number=page.page_number,
                        region_id=token.region_id,
                        token_ids=(tid,),
                        start=token.raw_span.start,
                        end=token.raw_span.end,
                        text=token.text,
                    )
                )
            content = UnitContent(
                policy=UNIT_POLICY,
                source_sha256=source.content_sha256,
                document_id=document.document_id,
                attempt_id=attempt.attempt_id,
                configuration_sha256=profile.configuration_sha256,
                conventions=profile.conventions,
                observation_sha256=observation_hashes,
                ordinal=ordinal,
                declaration=d,
                evidence=tuple(evidence),
            )
            input_hash = canonical_sha256(content)
            unit = MappingUnit(
                unit_id=uuid5(attempt.attempt_id, f"{UNIT_POLICY}/{ordinal}/{input_hash}"),
                attempt_id=attempt.attempt_id,
                primary_page=d.primary_page,
                page_numbers=tuple(sorted({e.page_number for e in evidence})),
                kind=d.kind,
                expected_roles=d.expected_roles,
                primary_region_ids=primary_ids,
                primary_token_ids=primary_tokens,
                context_token_ids=d.context_token_ids,
                input_sha256=input_hash,
                state="pending",
                error=None,
            )
            frozen.append(FrozenUnit(unit=unit, content=content))
        values = dict(
            version=UNIT_POLICY,
            source_sha256=source.content_sha256,
            document_id=document.document_id,
            attempt_id=attempt.attempt_id,
            configuration_sha256=profile.configuration_sha256,
            observation_sha256=observation_hashes,
            units=tuple(frozen),
        )
        # Serialize nested strict records once, then hash the same portable JSON primitives.
        payload = {
            **values,
            "document_id": str(document.document_id),
            "attempt_id": str(attempt.attempt_id),
            "units": [u.model_dump(mode="json") for u in frozen],
        }
        return MappingPlan.model_validate_json(
            encoded({**payload, "manifest_sha256": sha(encoded(payload))})
        )
    except UnitContractError:
        raise
    except (ValueError, TypeError, AttributeError, KeyError):
        raise UnitContractError("invalid_unit_plan", kind="invalid_evidence") from None


class MappedModelUnit(StrictRecord):
    frozen: FrozenUnit
    call: ModelCall
    response: UnitResponse


def merge_model_units(
    source: SourceObject,
    document: Document,
    attempt: Attempt,
    observations: tuple[PageObservation, ...],
    plan: MappingPlan,
    completed: tuple[MappedModelUnit, ...],
    profile: ProcessingProfile,
) -> tuple[RulesProposal, tuple[Finding, ...]]:
    """Merge complete source-bound model proposals; no inference or semantic correction.

    Source snippets retain the existing normalizer's occurrence semantics. Ambiguous/unreadable
    provider statuses are never promoted to extracted merely because a selected string parses.
    """
    rebuilt = freeze_mapping_units(
        source,
        document,
        attempt,
        observations,
        tuple(u.content.declaration for u in plan.units),
        profile,
    )
    if rebuilt != plan or tuple(c.frozen for c in completed) != plan.units:
        raise UnitContractError("incomplete_source_coverage", kind="invalid_evidence")
    resolver = EvidenceResolver(source, document, attempt, observations)
    normalizer = Normalizer(profile.conventions, profile.limits)
    scalar: dict[Role, list[tuple[str, tuple[ResolvedEvidence, ...]]]] = {
        role: [] for role in (*_SCALAR_HEADER_ROLES, "vendor_name", "currency")
    }
    rows: list[tuple[FrozenUnit, int, dict[Role, tuple[str, tuple[ResolvedEvidence, ...]]]]] = []
    findings: list[Finding] = []
    kinds = {c.frozen.unit.kind for c in completed}
    if not {"header", "totals"} <= kinds:
        raise UnitContractError("incomplete_source_coverage", kind="invalid_evidence")
    for item in completed:
        unit, call = item.frozen, item.call
        if call.error is not None or call.unit_id != unit.unit.unit_id:
            raise UnitContractError("invalid_evidence", kind="invalid_evidence")
        parsed = parse_response(
            encoded(item.response.model_dump(mode="json")).encode(), unit, profile
        )
        if unit.unit.kind == "table" and tuple(r.group for r in parsed.rows) != tuple(
            range(len(unit.content.groups))
        ):
            raise UnitContractError("incomplete_source_coverage", kind="invalid_evidence")
        universe = {e.handle: e for e in unit.content.evidence}

        def resolve(
            field: ProposedField,
            universe: dict[str, FrozenEvidence] = universe,
            unit: FrozenUnit = unit,
            call: ModelCall = call,
        ) -> tuple[str, tuple[ResolvedEvidence, ...]]:
            # Only parsed provider records enter this conversion.
            refs = []
            for span in field.spans:
                e = universe[span.id]
                page = next(p for p in observations if p.observation_id == e.observation_id)
                assert page.method is not None
                assert span.start is None or span.end is not None
                reference = EvidenceReference(
                    document_sha256=source.content_sha256,
                    attempt_id=attempt.attempt_id,
                    observation_id=e.observation_id,
                    page_number=e.page_number,
                    region_id=e.region_id,
                    token_ids=(),
                    raw_span=None
                    if span.start is None
                    else RawSpan(start=span.start, end=cast(int, span.end)),
                    method=page.method,
                    unit_id=unit.unit.unit_id,
                    call_id=call.call_id,
                )
                refs.append(
                    resolver.resolve_model(
                        reference,
                        unit=unit.unit.model_copy(update={"state": "mapped"}),
                        call=call,
                        role=field.role,
                    )
                )
            return field.status, tuple(refs)

        for field in parsed.fields:
            scalar[field.role].append(resolve(field))
        for row in parsed.rows:
            rows.append((unit, row.group, {field.role: resolve(field) for field in row.fields}))

    def normalize(
        role: Role,
        occurrences: list[tuple[str, tuple[ResolvedEvidence, ...]]],
        currency: object = None,
    ) -> FieldProposal:
        from extraction_workbench.normalization import NormalizationResult

        assert currency is None or isinstance(currency, NormalizationResult)
        sources = tuple(s for _, refs in occurrences for s in refs)
        if role in {"vendor_name", "description"} and sources:
            # One provider field may quote several ordered text fragments. Different fields
            # remain separate occurrences; no row/value similarity is used to join them.
            raw = "\n".join(s.raw_text or "" for s in sources) or None
            _bound(
                len(raw or ""), profile.limits.max_raw_text_characters, "max_raw_text_characters"
            )
            values = []
            unreadable = any(status == "unreadable" for status, _ in occurrences)
            for _, refs in occurrences:
                if refs:
                    parts = [
                        normalizer.normalize(role, (s,), unreadable=_corrupt((s,))).field
                        for s in refs
                    ]
                    unreadable |= any(f.status == "unreadable" for f in parts)
                    values.append(" ".join(f.value or "" for f in parts))
            status: Literal["unreadable", "ambiguous", "extracted"] = (
                "unreadable"
                if unreadable
                else "ambiguous"
                if (any(s == "ambiguous" for s, _ in occurrences) or len(set(values)) != 1)
                else "extracted"
            )
            if status == "extracted":
                _bound(
                    max(len(raw or ""), len(values[0])),
                    profile.limits.max_vendor_characters
                    if role == "vendor_name"
                    else profile.limits.max_description_characters,
                    "max_vendor_characters"
                    if role == "vendor_name"
                    else "max_description_characters",
                )
            field_type = VendorField if role == "vendor_name" else DescriptionField
            field: FieldProposal = field_type(
                value=values[0] if status == "extracted" else None,
                status=status,
                raw_text=raw,
                evidence=tuple(s.reference for s in sources),
                normalization_rule=f"extract-model-merge-v1/text-fragments/{profile.configuration_sha256}",
            )
            if status != "extracted":
                findings.append(
                    Finding(
                        code="source_unreadable" if unreadable else "source_ambiguous",
                        severity="warning",
                        field_paths=(role,),
                        page_numbers=tuple(sorted({r.page_number for r in field.evidence})),
                        evidence=field.evidence,
                        explanation="Observed model-selected text remains unresolved.",
                    )
                )
            return field
        result = normalizer.normalize(
            role,
            sources,
            coverage_complete=True,
            unreadable=any(status == "unreadable" for status, _ in occurrences),
            currency=currency,
        )
        findings.extend(result.findings)
        field = result.field
        if any(status == "ambiguous" for status, _ in occurrences) and field.status == "extracted":
            field = type(field).model_validate(
                {**field.model_dump(), "value": None, "status": "ambiguous"}
            )
            findings.append(
                Finding(
                    code="source_ambiguous",
                    severity="warning",
                    field_paths=(role,),
                    page_numbers=tuple(sorted({r.page_number for r in field.evidence})),
                    evidence=field.evidence,
                    explanation="The source proposal remains explicitly ambiguous.",
                )
            )
        return field

    # Currency controls supported monetary scales. Normalize it before any money fields.
    currency_field = normalize("currency", scalar["currency"])
    currency_sources = tuple(s for _, refs in scalar["currency"] for s in refs)
    currency_result = normalizer.normalize("currency", currency_sources, coverage_complete=True)
    currency_result = currency_result.model_copy(update={"field": currency_field})
    fields: dict[str, FieldProposal] = {"currency": currency_field}
    for role, occurrences in scalar.items():
        if role != "currency":
            fields[role] = normalize(
                role, occurrences, currency_result if role in _MONEY_ROLES else None
            )
    items = []
    for ordinal, (unit, group, values) in enumerate(rows):
        row_evidence = {e.region_id: e for e in unit.content.evidence}
        anchors = tuple(
            EvidenceReference(
                document_sha256=source.content_sha256,
                attempt_id=attempt.attempt_id,
                observation_id=row_evidence[rid].observation_id,
                page_number=row_evidence[rid].page_number,
                region_id=rid,
                token_ids=(),
                raw_span=None,
                method=cast(
                    Method,
                    next(
                        p.method
                        for p in observations
                        if p.observation_id == row_evidence[rid].observation_id
                    ),
                ),
                unit_id=None,
                call_id=None,
            )
            for rid in unit.content.groups[group]
        )
        row_fields = {
            role: normalize(role, [occurrence], currency_result if role in _MONEY_ROLES else None)
            for role, occurrence in values.items()
        }
        refs = anchors + tuple(ref for field in row_fields.values() for ref in field.evidence)
        items.append(
            LineItem.model_validate(
                dict(
                    row_id=uuid5(
                        attempt.attempt_id, f"extract-model-merge-v1/{unit.unit.unit_id}/{group}"
                    ),
                    source_order=ordinal,
                    page_numbers=tuple(sorted({r.page_number for r in refs})),
                    evidence=anchors,
                    **{role: field.model_dump() for role, field in row_fields.items()},
                )
            )
        )
    return RulesProposal.model_validate(
        dict(line_items=tuple(items), **{r: f.model_dump() for r, f in fields.items()})
    ), tuple(findings)


_SV_MONTHS: Final = {
    "januari": 1,
    "februari": 2,
    "mars": 3,
    "april": 4,
    "maj": 5,
    "juni": 6,
    "juli": 7,
    "augusti": 8,
    "september": 9,
    "oktober": 10,
    "november": 11,
    "december": 12,
}
_SV_AMOUNT = re.compile(r"[+-]?[0-9]+(?:[ \u00a0\u202f][0-9]{3})*,[0-9]{2}")
_SV_DATE = re.compile(r"([0-9]{1,2})\s+([A-Za-zåäöÅÄÖ]+)\s+([0-9]{4})")


def _map_swedish_invoice(
    mapper: RulesMapper,
    source: SourceObject,
    document: Document,
    attempt: Attempt,
    pages: tuple[PageObservation, ...],
    resolver: EvidenceResolver,
) -> RulesMappingResult:
    """Bounded source-only invoice path; its trigger cannot classify a receipt."""
    anchors: list[BoundaryAnchor] = []
    links: list[BoundaryPageLink] = []
    coverage: list[RulesCoverage] = []
    findings: list[Finding] = []

    def result(
        boundary: BoundaryDecision,
        proposal: RulesProposal | None = None,
        failure: Failure | None = None,
    ) -> RulesMappingResult:
        return RulesMappingResult(
            rules_version=SWEDISH_INVOICE_RULES_VERSION,
            configuration_sha256=mapper.profile.configuration_sha256,
            pipeline_id=attempt.version_manifest.pipeline_id,
            source_sha256=source.content_sha256,
            document_id=document.document_id,
            attempt_id=attempt.attempt_id,
            boundary=boundary,
            proposal=proposal,
            coverage=tuple(coverage),
            findings=tuple(findings),
            failure=failure,
        )

    def rejected(code: str, diagnostic: str) -> RulesMappingResult:
        boundary = _failure(document, attempt, code, (diagnostic,), tuple(anchors))
        return result(
            boundary.model_copy(update={"policy_version": SWEDISH_INVOICE_BOUNDARY_VERSION}),
            failure=boundary.failure,
        )

    if (
        attempt.profile_id != mapper.profile.profile_id
        or attempt.configuration_sha256 != mapper.profile.configuration_sha256
        or (
            mapper.audit is not None
            and audit_identity(mapper.audit) not in attempt.version_manifest.identities
        )
        or len(pages) != source.page_count
        or tuple(p.page_number for p in pages) != tuple(range(1, source.page_count + 1))
        or any(p.state != "observed" for p in pages)
    ):
        return rejected("unclassifiable_document", "incomplete_or_mismatched_source")

    page_bands: list[tuple[PageObservation, tuple[_Band, ...]]] = []
    try:
        for page in pages:
            _bound(len(page.regions), mapper.profile.limits.max_page_regions, "max_page_regions")
            _bound(len(page.tokens), mapper.profile.limits.max_page_tokens, "max_page_tokens")
            _bound(
                len(page.text or ""),
                mapper.profile.limits.max_page_characters,
                "max_page_characters",
            )
            if page.method != "native" and not (
                mapper.audit is not None and page.method == mapper.profile.ocr.engine == "paddleocr"
            ):
                return rejected("unclassifiable_document", "unsupported_observation_method")
            lines, problem = _lines(source, page, resolver)
            if problem:
                return rejected("unclassifiable_document", problem)
            page_bands.append((page, _rule_bands(lines)))
    except (EvidenceError, RulesMappingError, ValueError):
        return rejected("invalid_evidence", "swedish_source_resolution_failed")

    def span(
        page: PageObservation, line: _Line, start: int, end: int
    ) -> tuple[ResolvedEvidence, ...]:
        return _rule_slice(line, start, end, resolver, {t.token_id: t for t in page.tokens})

    def labelled(
        page: PageObservation,
        bands: tuple[_Band, ...],
        label: str,
        grammar: re.Pattern[str],
    ) -> tuple[_Line, _Line] | None:
        matches: list[tuple[_Line, _Line]] = []
        for index, band in enumerate(bands):
            for position, segment in enumerate(band.segments):
                if segment.text.strip().casefold() != label:
                    continue
                candidates = [
                    item
                    for item in band.segments[position + 1 :]
                    if grammar.fullmatch(item.text.strip())
                ]
                if not candidates and index + 1 < len(bands):
                    candidates = [
                        item
                        for item in bands[index + 1].segments
                        if grammar.fullmatch(item.text.strip())
                        and abs(item.pieces[0].left - segment.pieces[0].left)
                        <= 8 * max(item.pieces[0].height, segment.pieces[0].height)
                    ]
                if len(candidates) == 1:
                    matches.append((segment, candidates[0]))
                else:
                    return None
        return matches[0] if len(matches) == 1 else None

    heading = [
        line
        for band in page_bands[0][1]
        for line in band.segments
        if line.text.strip().casefold() == "faktura"
    ]
    if len(heading) != 1 or any(
        "kvitto" in (region.text or "").casefold() for page in pages for region in page.regions
    ):
        return rejected("unclassifiable_document", "invoice_heading_not_unique")
    anchors.append(_anchor("type", heading[0], document_type="invoice"))
    number_lines: list[tuple[PageObservation, _Line]] = []
    numbers: set[str] = set()
    for page, bands in page_bands:
        pair = labelled(page, bands, "fakturanummer", re.compile(r"[0-9]{5,20}"))
        if pair is None:
            return rejected("unclassifiable_document", "missing_page_invoice_number")
        label, value = pair
        number = value.text.strip()
        numbers.add(number)
        number_lines.append((page, value))
        anchor = _anchor("identity", value, document_type="invoice", number=number, preceding=label)
        anchors.append(anchor)
        links.append(
            BoundaryPageLink(
                page_number=page.page_number, relationship="identity", evidence=anchor.evidence
            )
        )
    if len(numbers) != 1:
        return rejected("multiple_documents", "conflicting_invoice_numbers")
    boundary = BoundaryDecision(
        policy_version=SWEDISH_INVOICE_BOUNDARY_VERSION,
        document_type="invoice",
        document_number=next(iter(numbers)),
        anchors=tuple(anchors),
        page_links=tuple(links),
        diagnostics=("swedish_invoice_identity_established",),
        failure=None,
    )

    def mapping_failure(code: str) -> RulesMappingResult:
        failure = Failure(
            code=code,
            message="Swedish invoice structure could not be mapped safely.",
            stage="mapping",
            document_id=document.document_id,
            attempt_id=attempt.attempt_id,
            page_number=None,
            unit_id=None,
            limit_name=None,
            configured_limit=None,
            observed_value=None,
            retryable=False,
        )
        return result(boundary, failure=failure)

    page1, bands1 = page_bands[0]
    date_pair = labelled(page1, bands1, "fakturadatum", _SV_DATE)
    if date_pair is None:
        return mapping_failure("unsupported_swedish_invoice_layout")
    date_line = date_pair[1]
    date_match = _SV_DATE.fullmatch(date_line.text.strip())
    assert date_match is not None
    try:
        month = _SV_MONTHS[date_match[2].casefold()]
        normalized_date = date(int(date_match[3]), month, int(date_match[1])).isoformat()
    except (KeyError, ValueError):
        return mapping_failure("unsupported_swedish_date")

    vendor_matches = [
        band.segments[0]
        for band in bands1
        if len(band.segments) >= 2
        and any(segment.text.lstrip().startswith("Org:") for segment in band.segments[1:])
        and re.fullmatch(r"[^:]{2,100}\s+(?:AB|HB|KB)", band.segments[0].text)
    ]
    if len(vendor_matches) != 1:
        return mapping_failure("unresolved_swedish_vendor")
    vendor_line = vendor_matches[0]

    total_matches: list[tuple[PageObservation, _Line]] = []
    for page, bands in page_bands:
        pair = labelled(page, bands, "summa att betala", _SV_AMOUNT)
        if pair is not None:
            total_matches.append((page, pair[1]))
    if len(total_matches) != 1:
        return mapping_failure("unresolved_swedish_total")
    total_page, total_line = total_matches[0]
    amount_sources: dict[str, tuple[ResolvedEvidence, ...]] = {
        "printed_total": span(total_page, total_line, 0, len(total_line.text))
    }
    currency_candidates: list[tuple[ResolvedEvidence, ...]] = []
    for band in bands1:
        total_band = any("summa att betala" in segment.text.casefold() for segment in band.segments)
        for segment in band.segments:
            text = segment.text
            tax_match = re.search(r"Varav moms\s+([0-9]+,[0-9]{2})\s+kr", text, re.I)
            if tax_match:
                if "printed_tax" in amount_sources:
                    return mapping_failure("ambiguous_swedish_tax")
                amount_sources["printed_tax"] = span(page1, segment, *tax_match.span(1))
            word = re.search(r"\bkronor\b", text, re.I)
            if word and total_band:
                currency_candidates.append(span(page1, segment, *word.span()))
    for page, bands in page_bands:
        for band in bands:
            for segment in band.segments:
                match = re.search(
                    r"underlag exkl\. moms\s+([0-9]+,[0-9]{2})\s+kr", segment.text, re.I
                )
                if "underlag exkl. moms" in segment.text.casefold() and match is None:
                    return mapping_failure("unsupported_swedish_subtotal")
                if match:
                    if "printed_subtotal" in amount_sources:
                        return mapping_failure("ambiguous_swedish_subtotal")
                    amount_sources["printed_subtotal"] = span(page, segment, *match.span(1))
    if len(currency_candidates) != 1 or "SEK" not in {
        c.code for c in mapper.profile.conventions.currencies
    }:
        return mapping_failure("unresolved_swedish_currency")
    currency_sources = currency_candidates[0]

    def amount(role: Role, sources: tuple[ResolvedEvidence, ...]) -> MoneyField:
        if not sources:
            return MoneyField.model_validate(
                mapper._normalizer.normalize(role, (), coverage_complete=True).field.model_dump()
            )
        raw = "".join(source.raw_text or "" for source in sources)
        if not _SV_AMOUNT.fullmatch(raw):
            raise RulesMappingError("unsupported_swedish_amount")
        try:
            normalized = format(
                Decimal(
                    raw.replace(" ", "")
                    .replace("\u00a0", "")
                    .replace("\u202f", "")
                    .replace(",", ".")
                ),
                ".2f",
            )
        except InvalidOperation:
            raise RulesMappingError("unsupported_swedish_amount") from None
        return MoneyField(
            value=normalized,
            status="extracted",
            raw_text=raw,
            evidence=tuple(source.reference for source in sources),
            normalization_rule=f"{SWEDISH_INVOICE_RULES_VERSION}/decimal-comma/{canonical_sha256(mapper.profile.conventions)}",
        )

    rows: list[LineItem] = []
    table_seen = False
    try:
        for page, bands in page_bands:
            for band in bands:
                text = " ".join(segment.text for segment in band.segments)
                if "Tjänst" in text and "Summa inkl. moms" in text:
                    table_seen = True
                    continue
                if not table_seen or len(band.segments) != 2:
                    continue
                description_line, value_line = band.segments
                if (
                    description_line.text.strip().casefold() == "avgift"
                    and value_line.text.strip().casefold() == "och öppn. avg."
                ):
                    continue  # Split continuation of the observed table heading.
                if not _SV_AMOUNT.fullmatch(value_line.text.strip()):
                    raise RulesMappingError("unsupported_swedish_row")
                if description_line.text.strip().casefold() == "totalt":
                    continue  # Printed category summary, not another charged item.
                description_sources = span(page, description_line, 0, len(description_line.text))
                value_sources = span(page, value_line, 0, len(value_line.text))
                if not description_sources or not value_sources:
                    raise RulesMappingError("unsupported_swedish_row")
                description, description_findings = mapper._text(
                    "description", (description_sources,), f"line_items[{len(rows)}].description"
                )
                findings.extend(description_findings)
                missing_quantity = mapper._normalizer.normalize(
                    "quantity", (), coverage_complete=True
                ).field.model_dump()
                missing_unit_price = mapper._normalizer.normalize(
                    "unit_price", (), coverage_complete=True
                ).field.model_dump()
                refs = description_line.evidence + value_line.evidence
                ordinal = len(rows)
                rows.append(
                    LineItem.model_validate(
                        dict(
                            row_id=uuid5(
                                attempt.attempt_id,
                                f"{SWEDISH_INVOICE_RULES_VERSION}/{ordinal}/"
                                + "/".join(str(r.region_id) for r in refs),
                            ),
                            source_order=ordinal,
                            page_numbers=(page.page_number,),
                            evidence=refs,
                            description=description,
                            quantity=missing_quantity,
                            unit_price=missing_unit_price,
                            printed_line_total=amount("printed_line_total", value_sources),
                        )
                    )
                )
        if not table_seen or not rows:
            return mapping_failure("unsupported_swedish_table")
        number_page, number_line = number_lines[0]
        number_sources = span(number_page, number_line, 0, len(number_line.text))
        date_sources = span(page1, date_line, 0, len(date_line.text))
        vendor_sources = span(page1, vendor_line, 0, len(vendor_line.text))
        if not number_sources or not date_sources or not vendor_sources:
            return mapping_failure("invalid_evidence")
        proposal = RulesProposal(
            vendor_name=VendorField.model_validate(
                mapper._text("vendor_name", (vendor_sources,), "vendor_name")[0].model_dump()
            ),
            document_number=DocumentNumberField.model_validate(
                mapper._normalizer.normalize("document_number", number_sources).field.model_dump()
            ),
            document_date=DocumentDateField(
                value=normalized_date,
                status="extracted",
                raw_text=date_line.text,
                evidence=tuple(s.reference for s in date_sources),
                normalization_rule=f"{SWEDISH_INVOICE_RULES_VERSION}/sv-month-date",
            ),
            currency=CurrencyField(
                value="SEK",
                status="extracted",
                raw_text="".join(s.raw_text or "" for s in currency_sources),
                evidence=tuple(s.reference for s in currency_sources),
                normalization_rule=f"{SWEDISH_INVOICE_RULES_VERSION}/printed-kronor",
            ),
            line_items=tuple(rows),
            printed_subtotal=amount("printed_subtotal", amount_sources.get("printed_subtotal", ())),
            printed_tax=amount("printed_tax", amount_sources.get("printed_tax", ())),
            printed_total=amount("printed_total", amount_sources["printed_total"]),
        )
        field_ids = {ref.region_id for field in proposal.fields() for ref in field.evidence}
        row_ids = {ref.region_id for row in rows for ref in row.evidence}
        for page in pages:
            tokens: dict[UUID, list[UUID]] = {r.region_id: [] for r in page.regions}
            for token in page.tokens:
                tokens[token.region_id].append(token.token_id)
            for region in page.regions:
                coverage.append(
                    RulesCoverage(
                        observation_id=page.observation_id,
                        page_number=page.page_number,
                        region_id=region.region_id,
                        token_ids=tuple(tokens[region.region_id]),
                        purpose="row"
                        if region.region_id in row_ids
                        else "field"
                        if region.region_id in field_ids
                        else "context",
                    )
                )
        return result(boundary, proposal)
    except (RulesMappingError, ValueError) as error:
        return mapping_failure(
            str(error) if isinstance(error, RulesMappingError) else "invalid_swedish_mapping_output"
        )
