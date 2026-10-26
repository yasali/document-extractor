"""Strict Extract records; these checks establish contracts, never semantic correctness.

Use model_validate_json at JSON boundaries. Python callers supply UUID/datetime objects and
tuples. Persistence, transforms, normalization, inference and scoring live in later tasks.
"""

from collections import Counter
from datetime import date, datetime, timedelta
from math import isfinite
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

SCHEMA_VERSION = "extract-v1"
LIMITS_VERSION = "extract-limits-v1"
MAX_UPLOAD_BYTES = 20_000_000
MAX_PAGES = 10
MAX_VENDOR_CHARACTERS = 512
MAX_DOCUMENT_NUMBER_CHARACTERS = 128
MAX_DESCRIPTION_CHARACTERS = 4_096
MAX_RAW_TEXT_CHARACTERS = 16_384
MAX_PAGE_CHARACTERS = 200_000
MAX_PAGE_REGIONS = 10_000
MAX_PAGE_TOKENS = 50_000
MAX_DOCUMENT_ROWS = 1_000

NonemptyText = Annotated[str, StringConstraints(min_length=1, pattern=r"\S")]
Sha256 = Annotated[str, StringConstraints(pattern=r"^[a-f0-9]{64}$")]
NonnegativeInt = Annotated[int, Field(ge=0)]
PageNumber = Annotated[int, Field(ge=1, le=MAX_PAGES)]
FiniteNumber = Annotated[float, Field(allow_inf_nan=False)]
NonnegativeNumber = Annotated[FiniteNumber, Field(ge=0)]
PositiveNumber = Annotated[FiniteNumber, Field(gt=0)]
VendorName = Annotated[NonemptyText, Field(max_length=MAX_VENDOR_CHARACTERS)]
DocumentNumber = Annotated[NonemptyText, Field(max_length=MAX_DOCUMENT_NUMBER_CHARACTERS)]
Description = Annotated[NonemptyText, Field(max_length=MAX_DESCRIPTION_CHARACTERS)]
RawText = Annotated[str, Field(max_length=MAX_RAW_TEXT_CHARACTERS)]
PageText = Annotated[str, Field(max_length=MAX_PAGE_CHARACTERS)]
MoneyValue = Annotated[str, StringConstraints(pattern=r"^-?(?:0|[1-9][0-9]*)\.[0-9]{2}$")]
QuantityValue = Annotated[str, StringConstraints(pattern=r"^-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?$")]
CurrencyCode = Annotated[str, StringConstraints(pattern=r"^[A-Z]{3}$")]
Method = Literal["native", "paddleocr", "tesseract"]
FieldStatus = Literal["extracted", "missing", "unreadable", "ambiguous", "derived"]
AttemptState = Literal["created", "running", "succeeded", "failed", "interrupted"]
PageState = Literal["pending", "observing", "observed", "failed"]
UnitState = Literal["pending", "mapping", "mapped", "failed"]


def _utc(value: datetime) -> datetime:
    if value.utcoffset() != timedelta(0):
        raise ValueError("timestamp must have an explicit UTC offset")
    return value


def _calendar_date(value: str) -> str:
    date.fromisoformat(value)
    return value


UtcInstant = Annotated[datetime, AfterValidator(_utc)]
DateValue = Annotated[
    str,
    StringConstraints(pattern=r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$"),
    AfterValidator(_calendar_date),
]


class StrictRecord(BaseModel):
    """Required fields, strict primitive types and immutable nested records/tuples."""

    model_config = ConfigDict(
        strict=True,
        extra="forbid",
        frozen=True,
        allow_inf_nan=False,
        revalidate_instances="always",
        hide_input_in_errors=True,
    )


class RawSpan(StrictRecord):
    start: NonnegativeInt
    end: NonnegativeInt

    @model_validator(mode="after")
    def ordered(self) -> Self:
        if self.end <= self.start:
            raise ValueError("span must have positive length")
        return self


class Point(StrictRecord):
    x: FiniteNumber
    y: FiniteNumber


class CanonicalBox(StrictRecord):
    x0: Annotated[FiniteNumber, Field(ge=0, le=1)]
    y0: Annotated[FiniteNumber, Field(ge=0, le=1)]
    x1: Annotated[FiniteNumber, Field(ge=0, le=1)]
    y1: Annotated[FiniteNumber, Field(ge=0, le=1)]

    @model_validator(mode="after")
    def positive_area(self) -> Self:
        if self.x0 >= self.x1 or self.y0 >= self.y1:
            raise ValueError("canonical box must have positive area")
        return self


class AffineTransform(StrictRecord):
    a: FiniteNumber
    b: FiniteNumber
    c: FiniteNumber
    d: FiniteNumber
    e: FiniteNumber
    f: FiniteNumber

    @model_validator(mode="after")
    def invertible(self) -> Self:
        determinant = self.a * self.d - self.b * self.c
        if not isfinite(determinant) or determinant == 0:
            raise ValueError("transform must be invertible")
        return self


class PageGeometry(StrictRecord):
    source_width: PositiveNumber
    source_height: PositiveNumber
    source_frame: Literal["pdf_bottom_left_points", "pdf_top_left_points", "image_top_left_pixels"]
    crop_box: tuple[FiniteNumber, FiniteNumber, FiniteNumber, FiniteNumber] | None
    rotation: Annotated[int, Field(ge=0, le=270)]
    bitmap_width: Annotated[int, Field(gt=0, le=6_000)]
    bitmap_height: Annotated[int, Field(gt=0, le=6_000)]
    render_dpi: Annotated[int, Field(gt=0)]
    source_to_canonical: AffineTransform
    preprocessing_transforms: tuple[AffineTransform, ...]
    orientation_normalized: bool

    @model_validator(mode="after")
    def valid_frame(self) -> Self:
        if self.rotation % 90:
            raise ValueError("rotation must be cardinal")
        if self.bitmap_width * self.bitmap_height > 12_000_000:
            raise ValueError("pixel_limit_exceeded")
        if self.crop_box is not None:
            x0, y0, x1, y1 = self.crop_box
            if x0 >= x1 or y0 >= y1:
                raise ValueError("crop box must have positive area")
        return self


class Failure(StrictRecord):
    code: NonemptyText
    message: NonemptyText
    stage: NonemptyText
    document_id: UUID | None
    attempt_id: UUID | None
    page_number: PageNumber | None
    unit_id: UUID | None
    limit_name: NonemptyText | None
    configured_limit: int | FiniteNumber | None
    observed_value: int | FiniteNumber | None
    retryable: bool


class SourceObject(StrictRecord):
    content_sha256: Sha256
    byte_count: Annotated[int, Field(gt=0, le=MAX_UPLOAD_BYTES)]
    detected_media_type: Literal["application/pdf", "image/png", "image/jpeg"]
    artifact_id: UUID
    page_count: PageNumber

    @model_validator(mode="after")
    def image_is_one_page(self) -> Self:
        if self.detected_media_type != "application/pdf" and self.page_count != 1:
            raise ValueError("an image represents one page")
        return self


class Document(StrictRecord):
    document_id: UUID
    source_sha256: Sha256
    original_filename: NonemptyText
    created_at: UtcInstant


class VersionIdentity(StrictRecord):
    component: NonemptyText
    version: NonemptyText | None
    content_sha256: Sha256 | None

    @model_validator(mode="after")
    def identified(self) -> Self:
        if self.version is None and self.content_sha256 is None:
            raise ValueError("version identity needs a version or content hash")
        return self


class VersionManifest(StrictRecord):
    pipeline_id: Sha256
    identities: tuple[VersionIdentity, ...]

    @model_validator(mode="after")
    def unique_components(self) -> Self:
        names = [identity.component for identity in self.identities]
        if not names or len(set(names)) != len(names):
            raise ValueError("manifest components must be present and unique")
        return self


class Attempt(StrictRecord):
    attempt_id: UUID
    document_id: UUID
    retry_of_attempt_id: UUID | None
    profile_id: NonemptyText
    configuration_sha256: Sha256
    version_manifest: VersionManifest
    state: AttemptState
    started_at: UtcInstant | None
    finished_at: UtcInstant | None
    reason: Failure | None

    @model_validator(mode="after")
    def consistent_state(self) -> Self:
        if self.retry_of_attempt_id == self.attempt_id:
            raise ValueError("an attempt cannot retry itself")
        terminal = self.state in {"succeeded", "failed", "interrupted"}
        if terminal != (self.finished_at is not None):
            raise ValueError("only terminal attempts have finished_at")
        if self.state in {"running", "succeeded"} and self.started_at is None:
            raise ValueError("running/succeeded attempts need started_at")
        if self.state == "created" and self.started_at is not None:
            raise ValueError("created attempt has not started")
        if self.started_at and self.finished_at and self.finished_at < self.started_at:
            raise ValueError("finished_at precedes started_at")
        if (self.state in {"failed", "interrupted"}) != (self.reason is not None):
            raise ValueError("failed/interrupted attempts need a reason")
        if self.reason is not None:
            if self.reason.attempt_id not in {None, self.attempt_id}:
                raise ValueError("reason belongs to another attempt")
            if self.reason.document_id not in {None, self.document_id}:
                raise ValueError("reason belongs to another document")
        return self


class Artifact(StrictRecord):
    artifact_id: UUID
    content_sha256: Sha256
    byte_count: NonnegativeInt
    kind: NonemptyText
    media_type: NonemptyText
    internal_locator: NonemptyText


class SourceRegion(StrictRecord):
    region_id: UUID
    observation_id: UUID
    raw_polygon: Annotated[tuple[Point, ...], Field(min_length=3)]
    canonical_bbox: CanonicalBox
    text: PageText | None
    recognition_score: FiniteNumber | None


class TextToken(StrictRecord):
    token_id: UUID
    region_id: UUID
    source_order: NonnegativeInt
    text: Annotated[PageText, Field(min_length=1)]
    raw_span: RawSpan


class RoutingSignals(StrictRecord):
    nonspace_characters: NonnegativeInt
    word_count: NonnegativeInt
    printable_ratio: Annotated[FiniteNumber, Field(ge=0, le=1)]
    invalid_boxes: NonnegativeInt
    reason: NonemptyText


class PageObservation(StrictRecord):
    observation_id: UUID
    attempt_id: UUID
    page_number: PageNumber
    state: PageState
    method: Method | None
    routing_signals: RoutingSignals | None
    geometry: PageGeometry | None
    text: PageText | None
    regions: Annotated[tuple[SourceRegion, ...], Field(max_length=MAX_PAGE_REGIONS)]
    tokens: Annotated[tuple[TextToken, ...], Field(max_length=MAX_PAGE_TOKENS)]
    source_artifact_ids: tuple[UUID, ...]
    error: Failure | None

    @model_validator(mode="after")
    def consistent_observation(self) -> Self:
        if (self.state == "failed") != (self.error is not None):
            raise ValueError("only failed pages have an error")
        if self.state == "observed":
            if self.method is None or self.geometry is None or self.routing_signals is None:
                raise ValueError("observed page needs method, geometry and routing signals")
            if not self.text or not self.text.strip() or not self.source_artifact_ids:
                raise ValueError("observed page needs usable text and source artifacts")
        regions = {region.region_id: region for region in self.regions}
        if len(regions) != len(self.regions):
            raise ValueError("duplicate region identity")
        if sum(len(region.text or "") for region in self.regions) > MAX_PAGE_CHARACTERS:
            raise ValueError("page text limit exceeded")
        for region in self.regions:
            if region.observation_id != self.observation_id:
                raise ValueError("region belongs to another observation")
        token_ids = [token.token_id for token in self.tokens]
        orders = [token.source_order for token in self.tokens]
        if len(set(token_ids)) != len(token_ids) or orders != sorted(set(orders)):
            raise ValueError("tokens must have unique identities and increasing source order")
        for token in self.tokens:
            source_region = regions.get(token.region_id)
            if source_region is None or source_region.text is None:
                raise ValueError("token needs a recognized region in this observation")
            if token.raw_span.end > len(source_region.text):
                raise ValueError("token span exceeds region text")
            if token.text != source_region.text[token.raw_span.start : token.raw_span.end]:
                raise ValueError("token text disagrees with its raw span")
        return self


class MappingUnit(StrictRecord):
    unit_id: UUID
    attempt_id: UUID
    primary_page: PageNumber
    page_numbers: Annotated[tuple[PageNumber, ...], Field(min_length=1, max_length=MAX_PAGES)]
    kind: Literal["header", "table", "totals", "document"]
    expected_roles: Annotated[tuple[NonemptyText, ...], Field(min_length=1)]
    primary_region_ids: Annotated[tuple[UUID, ...], Field(min_length=1)]
    primary_token_ids: tuple[UUID, ...]
    context_token_ids: tuple[UUID, ...]
    input_sha256: Sha256
    state: UnitState
    error: Failure | None

    @model_validator(mode="after")
    def declared_scope(self) -> Self:
        if self.page_numbers != tuple(sorted(set(self.page_numbers))):
            raise ValueError("unit page numbers must be sorted and unique")
        if self.primary_page not in self.page_numbers:
            raise ValueError("primary page is absent from unit pages")
        if self.kind != "document" and (
            len(self.page_numbers) > 3
            or any(abs(page - self.primary_page) > 1 for page in self.page_numbers)
        ):
            raise ValueError("only adjacent continuation context is allowed")
        for ids in (self.primary_region_ids, self.primary_token_ids, self.context_token_ids):
            if len(set(ids)) != len(ids):
                raise ValueError("duplicate source membership within a unit")
        if set(self.primary_token_ids) & set(self.context_token_ids):
            raise ValueError("primary tokens cannot also be context in the same unit")
        if (self.state == "failed") != (self.error is not None):
            raise ValueError("only failed units have an error")
        return self


class Usage(StrictRecord):
    input_tokens: NonnegativeInt | None
    output_tokens: NonnegativeInt | None


class ModelCall(StrictRecord):
    call_id: UUID
    unit_id: UUID
    call_number: Annotated[int, Field(ge=1, le=2)]
    unit_input_sha256: Sha256
    model_sha256: Sha256
    prompt_sha256: Sha256
    schema_sha256: Sha256
    request_artifact_id: UUID
    response_artifact_id: UUID | None
    usage: Usage
    duration: NonnegativeNumber
    finish_reason: NonemptyText | None
    error: Failure | None
    validation_error_kind: (
        Literal["syntax", "schema", "invalid_evidence", "semantic", "truncated"] | None
    )

    @model_validator(mode="after")
    def validation_is_observable(self) -> Self:
        if self.validation_error_kind is not None and self.error is None:
            raise ValueError("invalid output requires an error record")
        if self.error is None and self.response_artifact_id is None:
            raise ValueError("successful call needs its response artifact")
        return self


class EvidenceReference(StrictRecord):
    document_sha256: Sha256
    attempt_id: UUID
    observation_id: UUID
    page_number: PageNumber
    region_id: UUID
    token_ids: tuple[UUID, ...]
    raw_span: RawSpan | None
    method: Method
    unit_id: UUID | None
    call_id: UUID | None

    @model_validator(mode="after")
    def bound_reference(self) -> Self:
        if (self.unit_id is None) != (self.call_id is None):
            raise ValueError("model evidence binds both unit and call identities")
        if len(set(self.token_ids)) != len(self.token_ids):
            raise ValueError("duplicate evidence token identity")
        return self


class FieldProposal(StrictRecord):
    value: str | None
    status: FieldStatus
    raw_text: RawText | None
    evidence: tuple[EvidenceReference, ...]
    normalization_rule: NonemptyText | None

    @model_validator(mode="after")
    def explicit_meaning(self) -> Self:
        if self.status == "derived":
            raise ValueError("derived values are unavailable in Extract")
        if self.status == "extracted":
            if self.value is None or not self.raw_text or not self.raw_text.strip():
                raise ValueError("extracted fields need a value and source text")
            if not self.evidence:
                raise ValueError("extracted fields need evidence")
            if not any(ref.raw_span is not None or ref.token_ids for ref in self.evidence):
                raise ValueError("extracted fields need recognized source spans/tokens")
            if self.value != self.raw_text and self.normalization_rule is None:
                raise ValueError("changed source text requires a normalization rule identity")
        elif self.value is not None:
            raise ValueError("unresolved fields have null values")
        if self.status == "missing":
            if self.raw_text is not None or self.evidence or self.normalization_rule is not None:
                raise ValueError("missing fields have no invented text, evidence or rule")
        elif not self.evidence:
            raise ValueError("present fields need observed evidence")
        if self.status == "ambiguous" and (not self.raw_text or not self.raw_text.strip()):
            raise ValueError("ambiguous fields retain observable alternatives/text")
        return self


def _source_length(raw_text: str | None, status: FieldStatus, maximum: int) -> None:
    if status == "extracted" and raw_text is not None and len(raw_text) > maximum:
        raise ValueError(
            f"original_text_limit_exceeded: configured={maximum}, observed={len(raw_text)}"
        )


class VendorField(FieldProposal):
    value: VendorName | None

    @model_validator(mode="after")
    def bounded_source(self) -> Self:
        _source_length(self.raw_text, self.status, MAX_VENDOR_CHARACTERS)
        return self


class DocumentNumberField(FieldProposal):
    value: DocumentNumber | None

    @model_validator(mode="after")
    def bounded_source(self) -> Self:
        _source_length(self.raw_text, self.status, MAX_DOCUMENT_NUMBER_CHARACTERS)
        return self


class DescriptionField(FieldProposal):
    value: Description | None

    @model_validator(mode="after")
    def bounded_source(self) -> Self:
        _source_length(self.raw_text, self.status, MAX_DESCRIPTION_CHARACTERS)
        return self


class DocumentDateField(FieldProposal):
    value: DateValue | None


class CurrencyField(FieldProposal):
    value: CurrencyCode | None


class MoneyField(FieldProposal):
    value: MoneyValue | None


class QuantityField(FieldProposal):
    value: QuantityValue | None


class Finding(StrictRecord):
    code: NonemptyText
    severity: Literal["info", "warning", "error"]
    field_paths: tuple[NonemptyText, ...]
    page_numbers: tuple[PageNumber, ...]
    evidence: tuple[EvidenceReference, ...]
    explanation: NonemptyText


class LineItem(StrictRecord):
    row_id: UUID
    source_order: NonnegativeInt
    page_numbers: Annotated[tuple[PageNumber, ...], Field(min_length=1, max_length=MAX_PAGES)]
    evidence: Annotated[tuple[EvidenceReference, ...], Field(min_length=1)]
    description: DescriptionField
    quantity: QuantityField
    unit_price: MoneyField
    printed_line_total: MoneyField

    def all_evidence(self) -> tuple[EvidenceReference, ...]:
        return (
            self.evidence
            + self.description.evidence
            + self.quantity.evidence
            + self.unit_price.evidence
            + self.printed_line_total.evidence
        )

    def mapping_evidence(self) -> tuple[EvidenceReference, ...]:
        return tuple(ref for _, refs in self.mapping_fields() for ref in refs)

    def mapping_fields(self) -> tuple[tuple[str, tuple[EvidenceReference, ...]], ...]:
        return (
            ("description", self.description.evidence),
            ("quantity", self.quantity.evidence),
            ("unit_price", self.unit_price.evidence),
            ("printed_line_total", self.printed_line_total.evidence),
        )

    @model_validator(mode="after")
    def source_pages(self) -> Self:
        pages = tuple(sorted({ref.page_number for ref in self.all_evidence()}))
        if self.page_numbers != pages:
            raise ValueError("row pages must match its source associations")
        return self


class PageOutcome(StrictRecord):
    observation_id: UUID
    attempt_id: UUID
    page_number: PageNumber
    state: PageState
    method: Method | None
    error: Failure | None

    @model_validator(mode="after")
    def consistent_outcome(self) -> Self:
        if (self.state == "failed") != (self.error is not None):
            raise ValueError("only failed outcomes have an error")
        if self.state == "observed" and self.method is None:
            raise ValueError("observed outcome needs a method")
        return self


class CandidateExtraction(StrictRecord):
    schema_version: Literal["extract-v1"]
    document_id: UUID
    document_type: Literal["invoice", "quotation"]
    document_type_evidence: Annotated[tuple[EvidenceReference, ...], Field(min_length=1)]
    extraction_id: UUID
    pipeline_id: Sha256
    attempt_id: UUID
    vendor_name: VendorField
    document_number: DocumentNumberField
    document_date: DocumentDateField
    currency: CurrencyField
    line_items: Annotated[tuple[LineItem, ...], Field(max_length=MAX_DOCUMENT_ROWS)]
    printed_subtotal: MoneyField
    printed_tax: MoneyField
    printed_total: MoneyField
    page_outcomes: Annotated[tuple[PageOutcome, ...], Field(min_length=1, max_length=MAX_PAGES)]
    findings: tuple[Finding, ...]
    processing_outcome: Literal["complete"]
    proposal_only: bool

    @field_validator("proposal_only")
    @classmethod
    def unapproved(cls, value: bool) -> bool:
        if not value:
            raise ValueError("Extract is proposal-only")
        return value

    def all_evidence(self) -> tuple[EvidenceReference, ...]:
        refs = (
            self.document_type_evidence
            + self.vendor_name.evidence
            + self.document_number.evidence
            + self.document_date.evidence
            + self.currency.evidence
            + self.printed_subtotal.evidence
            + self.printed_tax.evidence
            + self.printed_total.evidence
        )
        return (
            refs
            + tuple(ref for row in self.line_items for ref in row.all_evidence())
            + tuple(ref for finding in self.findings for ref in finding.evidence)
        )

    def mapping_evidence(self) -> tuple[EvidenceReference, ...]:
        return tuple(ref for _, refs in self.mapping_fields() for ref in refs)

    def mapping_fields(self) -> tuple[tuple[str, tuple[EvidenceReference, ...]], ...]:
        return (
            ("vendor_name", self.vendor_name.evidence),
            ("document_number", self.document_number.evidence),
            ("document_date", self.document_date.evidence),
            ("currency", self.currency.evidence),
            ("printed_subtotal", self.printed_subtotal.evidence),
            ("printed_tax", self.printed_tax.evidence),
            ("printed_total", self.printed_total.evidence),
        ) + tuple(field for row in self.line_items for field in row.mapping_fields())

    @model_validator(mode="after")
    def complete_source_shape(self) -> Self:
        pages = {page.page_number: page for page in self.page_outcomes}
        if tuple(pages) != tuple(range(1, len(self.page_outcomes) + 1)):
            raise ValueError("candidate pages must cover 1..N in source order")
        for page in self.page_outcomes:
            if page.attempt_id != self.attempt_id or page.state != "observed":
                raise ValueError("complete candidate requires every page observed in this attempt")
        row_ids = [row.row_id for row in self.line_items]
        orders = [row.source_order for row in self.line_items]
        if len(set(row_ids)) != len(row_ids) or orders != sorted(set(orders)):
            raise ValueError("rows need unique identities and increasing source order")
        anchors = [
            frozenset(
                (
                    ref.observation_id,
                    ref.region_id,
                    ref.raw_span.start if ref.raw_span is not None else None,
                    ref.raw_span.end if ref.raw_span is not None else None,
                )
                for ref in row.evidence
            )
            for row in self.line_items
        ]
        if len(set(anchors)) != len(anchors):
            raise ValueError("different rows cannot reuse the same source anchors")
        for ref in self.all_evidence():
            source_page = pages.get(ref.page_number)
            if ref.attempt_id != self.attempt_id or source_page is None:
                raise ValueError("evidence belongs to another attempt/page")
            if ref.observation_id != source_page.observation_id or ref.method != source_page.method:
                raise ValueError("evidence observation/method differs from page outcome")
        if len({ref.document_sha256 for ref in self.all_evidence()}) != 1:
            raise ValueError("candidate evidence must share one source identity")
        return self


class Candidate(StrictRecord):
    candidate_id: UUID
    attempt_id: UUID
    schema_version: Literal["extract-v1"]
    candidate_artifact_id: UUID
    proposal_only: bool

    @field_validator("proposal_only")
    @classmethod
    def unapproved(cls, value: bool) -> bool:
        if not value:
            raise ValueError("candidate records cannot grant approval")
        return value


class CurrencySupport(StrictRecord):
    code: CurrencyCode
    minor_units: int

    @field_validator("minor_units")
    @classmethod
    def supported_scale(cls, value: int) -> int:
        if value != 2:
            raise ValueError("Extract initially supports two minor-unit decimals")
        return value


class CurrencyPolicy(StrictRecord):
    policy_sha256: Sha256
    currencies: Annotated[tuple[CurrencySupport, ...], Field(min_length=1)]

    @model_validator(mode="after")
    def unique_codes(self) -> Self:
        codes = [currency.code for currency in self.currencies]
        if len(set(codes)) != len(codes):
            raise ValueError("currency codes must be unique")
        return self


class CandidateEnvelope(StrictRecord):
    """Host-side aggregate checks; no DB publication or geometric/semantic proof."""

    source: SourceObject
    document: Document
    attempt: Attempt
    observations: Annotated[tuple[PageObservation, ...], Field(min_length=1, max_length=MAX_PAGES)]
    units: Annotated[
        tuple[MappingUnit, ...], Field(min_length=1, max_length=MAX_PAGES * MAX_PAGE_REGIONS)
    ]
    model_calls: Annotated[
        tuple[ModelCall, ...], Field(max_length=2 * MAX_PAGES * MAX_PAGE_REGIONS)
    ]
    mode: Literal["rules", "model"]
    currency_policy: CurrencyPolicy
    candidate_record: Candidate
    candidate: CandidateExtraction

    @model_validator(mode="after")
    def source_bound_candidate(self) -> Self:
        candidate = self.candidate
        if self.document.source_sha256 != self.source.content_sha256:
            raise ValueError("document/source identity mismatch")
        if candidate.document_id != self.document.document_id:
            raise ValueError("candidate belongs to another document")
        if self.attempt.document_id != self.document.document_id:
            raise ValueError("attempt belongs to another document")
        if candidate.attempt_id != self.attempt.attempt_id or self.attempt.state != "succeeded":
            raise ValueError("complete candidate requires its succeeded attempt record")
        if candidate.pipeline_id != self.attempt.version_manifest.pipeline_id:
            raise ValueError("candidate pipeline identity mismatch")
        record = self.candidate_record
        if (
            record.attempt_id != candidate.attempt_id
            or record.candidate_id != candidate.extraction_id
        ):
            raise ValueError("candidate record identity mismatch")
        currency = candidate.currency.value
        if currency is not None and currency not in {
            c.code for c in self.currency_policy.currencies
        }:
            raise ValueError("currency is not supported by the selected policy")
        pages = {page.page_number: page for page in self.observations}
        expected_pages = set(range(1, self.source.page_count + 1))
        if len(pages) != len(self.observations) or set(pages) != expected_pages:
            raise ValueError("observations must cover every source page exactly once")
        if len({page.observation_id for page in self.observations}) != len(self.observations):
            raise ValueError("observation identity reused across pages")
        for page in self.observations:
            if page.state != "observed" or page.attempt_id != candidate.attempt_id:
                raise ValueError("required page failed, unfinished or belongs to another attempt")
        if len(candidate.page_outcomes) != len(pages):
            raise ValueError("candidate page coverage differs from saved observations")
        for outcome in candidate.page_outcomes:
            page = pages[outcome.page_number]
            if outcome.observation_id != page.observation_id or outcome.method != page.method:
                raise ValueError("candidate outcome differs from its actual page observation")
        regions = {
            region.region_id: (page, region)
            for page in self.observations
            for region in page.regions
        }
        tokens = {
            token.token_id: (page, token) for page in self.observations for token in page.tokens
        }
        if len(regions) != sum(len(page.regions) for page in self.observations):
            raise ValueError("region identity reused across pages")
        if len(tokens) != sum(len(page.tokens) for page in self.observations):
            raise ValueError("token identity reused across pages")
        units = {unit.unit_id: unit for unit in self.units}
        if self.mode == "rules" and any(unit.kind == "document" for unit in self.units):
            raise ValueError("document model units require model mode")
        if len(units) != len(self.units):
            raise ValueError("duplicate unit identity")
        region_coverage: Counter[UUID] = Counter()
        token_coverage: Counter[UUID] = Counter()
        for unit in self.units:
            if unit.state != "mapped" or unit.attempt_id != candidate.attempt_id:
                raise ValueError("required unit failed, unfinished or belongs to another attempt")
            if not set(unit.page_numbers) <= expected_pages:
                raise ValueError("unit references an unknown page")
            for region_id in unit.primary_region_ids:
                if region_id not in regions or (
                    regions[region_id][0].page_number not in unit.page_numbers
                    if unit.kind == "document"
                    else regions[region_id][0].page_number != unit.primary_page
                ):
                    raise ValueError("primary region is outside the unit primary page")
            for token_id in unit.primary_token_ids:
                if (
                    token_id not in tokens
                    or tokens[token_id][1].region_id not in unit.primary_region_ids
                ):
                    raise ValueError("primary token is outside the unit regions")
            for token_id in unit.context_token_ids:
                if (
                    token_id not in tokens
                    or tokens[token_id][0].page_number not in unit.page_numbers
                ):
                    raise ValueError("context token is outside the supplied source pages")
            region_coverage.update(unit.primary_region_ids)
            token_coverage.update(unit.primary_token_ids)
        if region_coverage != Counter({region_id: 1 for region_id in regions}):
            raise ValueError("every region needs exactly one primary coverage assignment")
        if token_coverage != Counter({token_id: 1 for token_id in tokens}):
            raise ValueError("every token needs exactly one primary coverage assignment")
        calls = {call.call_id: call for call in self.model_calls}
        if len(calls) != len(self.model_calls):
            raise ValueError("duplicate call identity")
        if self.mode == "rules" and calls:
            raise ValueError("rules profile must not contain model calls")
        histories: dict[UUID, list[ModelCall]] = {unit_id: [] for unit_id in units}
        for call in self.model_calls:
            if call.unit_id not in units:
                raise ValueError("call belongs to an unknown unit")
            if call.unit_input_sha256 != units[call.unit_id].input_sha256:
                raise ValueError("call changed the frozen source universe")
            histories[call.unit_id].append(call)
        for unit in self.units:
            history = sorted(
                histories[unit.unit_id],
                key=lambda call: call.call_number,
            )
            if self.mode == "model":
                if [call.call_number for call in history] not in ([1], [1, 2]):
                    raise ValueError("model units require one initial call and at most one repair")
                if history[-1].error is not None:
                    raise ValueError("failed model call cannot publish a complete candidate")
            if len(history) == 2:
                first, second = history
                if (
                    first.error is None
                    or first.error.code != "invalid_model_output"
                    or first.validation_error_kind not in {"syntax", "schema"}
                    or first.finish_reason in {"length", "max_tokens"}
                ):
                    raise ValueError("only syntax/schema shape errors permit repair")
                if (first.model_sha256, first.schema_sha256) != (
                    second.model_sha256,
                    second.schema_sha256,
                ):
                    raise ValueError("repair changed model/schema identity")
        mapped_roles: dict[EvidenceReference, set[str]] = {}
        for role, refs in candidate.mapping_fields():
            for ref in refs:
                mapped_roles.setdefault(ref, set()).add(role)
        for ref in candidate.all_evidence():
            if ref.document_sha256 != self.source.content_sha256:
                raise ValueError("foreign source evidence")
            if ref.region_id not in regions:
                raise ValueError("unknown evidence region")
            page, region = regions[ref.region_id]
            if (
                ref.observation_id != page.observation_id
                or ref.page_number != page.page_number
                or ref.method != page.method
            ):
                raise ValueError("foreign observation/page/method evidence")
            if ref.raw_span is not None:
                if region.text is None or ref.raw_span.end > len(region.text):
                    raise ValueError("evidence span exceeds observed text")
            for token_id in ref.token_ids:
                if token_id not in tokens or tokens[token_id][1].region_id != region.region_id:
                    raise ValueError("evidence token is outside its observed region")
                token_span = tokens[token_id][1].raw_span
                if ref.raw_span is not None and (
                    token_span.end <= ref.raw_span.start or token_span.start >= ref.raw_span.end
                ):
                    raise ValueError("evidence token and span do not overlap")
            if self.mode == "rules":
                if ref.unit_id is not None:
                    raise ValueError("rules evidence cannot claim a model call")
            else:
                if ref.unit_id is None or ref.call_id is None:
                    if ref in mapped_roles:
                        raise ValueError("mapped fields need supplied unit/call identities")
                    # Classification, row anchors and host findings may precede inference.
                    continue
                if ref.unit_id not in units or ref.call_id not in calls:
                    raise ValueError("model evidence needs a known supplied unit/call")
                unit = units[ref.unit_id]
                call = calls[ref.call_id]
                if call.unit_id != unit.unit_id or call.error is not None:
                    raise ValueError("evidence references a failed/foreign model call")
                if not mapped_roles.get(ref, set()) <= set(unit.expected_roles):
                    raise ValueError("mapped role is outside the unit's declared fields")
                supplied_tokens = set(unit.primary_token_ids + unit.context_token_ids)
                supplied_regions = set(unit.primary_region_ids) | {
                    tokens[token_id][1].region_id for token_id in unit.context_token_ids
                }
                if (
                    ref.region_id not in supplied_regions
                    or not set(ref.token_ids) <= supplied_tokens
                ):
                    raise ValueError("model evidence was not supplied to this unit")
        return self


class StageEvent(StrictRecord):
    event_id: UUID
    sequence: NonnegativeInt
    attempt_id: UUID
    page_number: PageNumber | None
    unit_id: UUID | None
    call_id: UUID | None
    stage: NonemptyText
    state: NonemptyText
    elapsed_seconds: NonnegativeNumber
    error: Failure | None
    details: tuple[NonemptyText, ...]


class EvaluationCount(StrictRecord):
    name: NonemptyText
    correct: NonnegativeInt | None
    denominator: NonnegativeInt

    @model_validator(mode="after")
    def valid_count(self) -> Self:
        if self.correct is not None and self.correct > self.denominator:
            raise ValueError("correct count exceeds denominator")
        return self


class EvaluationCase(StrictRecord):
    case_id: NonemptyText
    source_sha256: Sha256
    document_id: UUID | None
    attempt_id: UUID | None
    state: Literal["succeeded", "failed", "interrupted", "unavailable", "unsupported"]
    field_status_row_outcomes: tuple[EvaluationCount, ...]
    unsupported_fills: NonnegativeInt
    exact_document_correct: bool | None
    duration: NonnegativeNumber | None
    usage: Usage
    trace_artifact_ids: tuple[UUID, ...]
    error: Failure | None

    @model_validator(mode="after")
    def failures_are_not_exact_successes(self) -> Self:
        if self.state != "succeeded":
            if self.error is None or self.exact_document_correct is True:
                raise ValueError(
                    "failed/unavailable cases need errors and cannot claim exact success"
                )
        elif self.error is not None:
            raise ValueError("successful execution has no technical error")
        return self


class EvaluationRun(StrictRecord):
    run_id: UUID
    dataset_sha256: Sha256
    configuration_sha256: Sha256
    code_identity: NonemptyText
    mode: Literal["rules", "model", "simulated"]
    case_outcomes: tuple[EvaluationCase, ...]
    counts: tuple[EvaluationCount, ...]
    report_artifact_id: UUID

    @model_validator(mode="after")
    def unique_cases(self) -> Self:
        ids = [case.case_id for case in self.case_outcomes]
        if len(set(ids)) != len(ids):
            raise ValueError("evaluation case identities must be unique")
        return self
