"""Conservative source-backed document boundaries over trusted, complete saved observations.

This module currently implements only T014, not field/row mapping or candidate publication.
The English line grammar and geometric assembly are versioned recognition heuristics, not a
semantic guarantee. In particular, reference headers can cause false alarms and colliding
business identifiers can conceal bundles. See docs/evidence/extract/T014.md for the frozen scope.
"""

import re
from collections import Counter
from dataclasses import dataclass
from typing import Final, Literal
from uuid import UUID

from extraction_workbench.contracts import (
    Attempt,
    Document,
    DocumentNumber,
    EvidenceReference,
    Failure,
    PageNumber,
    PageObservation,
    RawSpan,
    SourceObject,
    StrictRecord,
)
from extraction_workbench.evidence import EvidenceError, EvidenceResolver

BOUNDARY_VERSION: Final = "extract-boundary-v1"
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
    policy_version: Literal["extract-boundary-v1"]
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


def check_document_boundary(
    source: SourceObject,
    document: Document,
    attempt: Attempt,
    observations: tuple[PageObservation, ...],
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
        anchors += _scan(lines)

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
