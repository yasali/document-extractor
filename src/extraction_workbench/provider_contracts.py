"""Frozen model input/shape contracts. No inference, normalization, storage or retries.

Counts are supplied by an explicit trusted boundary; this module does not certify a tokenizer.
Source-local handles expose only declared verbatim text, never authoritative provider geometry.
"""

import hashlib
import json
import re
from collections.abc import Callable
from importlib.resources import files
from typing import Annotated, Any, Final, Literal, Self
from uuid import UUID, uuid5

from jinja2 import Environment, StrictUndefined
from pydantic import Field, model_validator

from extraction_workbench.config import (
    ConfigurationError,
    Conventions,
    ProcessingProfile,
    canonical_sha256,
)
from extraction_workbench.contracts import (
    MAX_DOCUMENT_ROWS,
    MAX_PAGE_CHARACTERS,
    MAX_PAGE_REGIONS,
    MAX_PAGE_TOKENS,
    Failure,
    MappingUnit,
    PageNumber,
    Sha256,
    StrictRecord,
)
from extraction_workbench.normalization import Role

UNIT_POLICY: Final = "extract-mapping-units-v1"
UnitKind = Literal["header", "table", "totals"]
PromptRevision = Literal["v1", "offsets-v2", "quotes-v3"]
ROLES: dict[str, tuple[Role, ...]] = {
    "header": ("vendor_name", "document_number", "document_date", "currency"),
    "table": ("description", "quantity", "unit_price", "printed_line_total"),
    "totals": ("printed_subtotal", "printed_tax", "printed_total"),
}


class UnitContractError(ValueError):
    """Fixed safe code and classification; no source text or validation dump."""

    def __init__(self, code: str, *, kind: str = "schema") -> None:
        super().__init__(code)
        self.kind = kind


def encoded(value: Any) -> str:
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False
    )


def sha(value: str | bytes) -> str:
    return hashlib.sha256(value.encode() if isinstance(value, str) else value).hexdigest()


class UnitDeclaration(StrictRecord):
    primary_page: PageNumber
    kind: UnitKind
    groups: Annotated[
        tuple[tuple[UUID, ...], ...], Field(min_length=1, max_length=MAX_PAGE_REGIONS)
    ]
    expected_roles: tuple[Role, ...]
    context_token_ids: Annotated[tuple[UUID, ...], Field(max_length=3 * MAX_PAGE_TOKENS)]

    @model_validator(mode="after")
    def complete_groups(self) -> Self:
        ids = tuple(i for group in self.groups for i in group)
        if (
            not all(self.groups)
            or len(ids) > MAX_PAGE_REGIONS
            or len(ids) != len(set(ids))
            or self.expected_roles != ROLES[self.kind]
            or len(self.context_token_ids) != len(set(self.context_token_ids))
        ):
            raise ValueError("invalid_unit_declaration")
        return self


class FrozenEvidence(StrictRecord):
    handle: str
    primary: bool
    observation_id: UUID
    page_number: PageNumber
    region_id: UUID
    token_ids: tuple[UUID, ...]
    start: int | None
    end: int | None
    text: Annotated[str | None, Field(max_length=MAX_PAGE_CHARACTERS)]


class UnitContent(StrictRecord):
    policy: Literal["extract-mapping-units-v1"]
    source_sha256: Sha256
    document_id: UUID
    attempt_id: UUID
    configuration_sha256: Sha256
    conventions: Conventions
    observation_sha256: tuple[Sha256, ...]
    ordinal: Annotated[int, Field(ge=0)]
    declaration: UnitDeclaration
    evidence: Annotated[tuple[FrozenEvidence, ...], Field(min_length=1)]

    @property
    def groups(self) -> tuple[tuple[UUID, ...], ...]:
        return self.declaration.groups

    def provider_data(self) -> dict[str, Any]:
        # Paths/IDs stay in the host manifest. Printed source text is retained as inert data,
        # including any document-authored links or instruction-like strings.
        group = {rid: n for n, ids in enumerate(self.groups) for rid in ids}
        return {
            "kind": self.declaration.kind,
            "roles": self.declaration.expected_roles,
            "conventions": self.conventions.model_dump(mode="json"),
            "evidence": [
                dict(
                    id=e.handle,
                    primary=e.primary,
                    group=group[e.region_id] if e.primary else None,
                    text=e.text,
                )
                for e in self.evidence
            ],
        }


class FrozenUnit(StrictRecord):
    unit: MappingUnit
    content: UnitContent

    @model_validator(mode="after")
    def bound_input(self) -> Self:
        unit, content = self.unit, self.content
        d = content.declaration
        primary = tuple(e for e in content.evidence if e.primary)
        context = tuple(e for e in content.evidence if not e.primary)
        if (
            unit.input_sha256 != canonical_sha256(content)
            or unit.unit_id
            != uuid5(content.attempt_id, f"{UNIT_POLICY}/{content.ordinal}/{unit.input_sha256}")
            or unit.attempt_id != content.attempt_id
            or (unit.primary_page, unit.kind, unit.expected_roles)
            != (d.primary_page, d.kind, d.expected_roles)
            or tuple(e.region_id for e in primary) != tuple(i for g in d.groups for i in g)
            or unit.primary_region_ids != tuple(e.region_id for e in primary)
            or unit.primary_token_ids != tuple(i for e in primary for i in e.token_ids)
            or unit.context_token_ids != tuple(i for e in context for i in e.token_ids)
            or unit.context_token_ids != d.context_token_ids
            or unit.page_numbers != tuple(sorted({e.page_number for e in content.evidence}))
            or tuple(e.handle for e in content.evidence)
            != tuple(f"e{i}" for i in range(len(content.evidence)))
        ):
            raise ValueError("unit_input_mismatch")
        return self


class MappingPlan(StrictRecord):
    version: Literal["extract-mapping-units-v1"]
    source_sha256: Sha256
    document_id: UUID
    attempt_id: UUID
    configuration_sha256: Sha256
    observation_sha256: tuple[Sha256, ...]
    units: Annotated[tuple[FrozenUnit, ...], Field(min_length=1)]
    manifest_sha256: Sha256

    @model_validator(mode="after")
    def bound_manifest(self) -> Self:
        if (
            sha(encoded(self.model_dump(mode="json", exclude={"manifest_sha256"})))
            != self.manifest_sha256
        ):
            raise ValueError("unit_manifest_mismatch")
        for n, frozen in enumerate(self.units):
            c = frozen.content
            if (
                c.source_sha256,
                c.document_id,
                c.attempt_id,
                c.configuration_sha256,
                c.observation_sha256,
                c.ordinal,
            ) != (
                self.source_sha256,
                self.document_id,
                self.attempt_id,
                self.configuration_sha256,
                self.observation_sha256,
                n,
            ):
                raise ValueError("unit_manifest_mismatch")
        for ids in (
            tuple(u.unit.unit_id for u in self.units),
            tuple(i for u in self.units for i in u.unit.primary_region_ids),
            tuple(i for u in self.units for i in u.unit.primary_token_ids),
        ):
            if len(ids) != len(set(ids)):
                raise ValueError("duplicate_primary_assignment")
        return self


class ProposedSpan(StrictRecord):
    id: Annotated[str, Field(min_length=1, max_length=128)]
    start: int | None
    end: int | None


class ProposedField(StrictRecord):
    role: Role
    status: Literal["extracted", "missing", "unreadable", "ambiguous"]
    spans: Annotated[tuple[ProposedSpan, ...], Field(max_length=MAX_PAGE_REGIONS)]


class ProposedRow(StrictRecord):
    group: Annotated[int, Field(ge=0)]
    fields: Annotated[tuple[ProposedField, ...], Field(max_length=4)]


class UnitResponse(StrictRecord):
    fields: Annotated[tuple[ProposedField, ...], Field(max_length=7)]
    rows: Annotated[tuple[ProposedRow, ...], Field(max_length=MAX_DOCUMENT_ROWS)]


def compact_schema(kind: UnitKind) -> dict[str, Any]:
    if kind not in ROLES:
        raise UnitContractError("invalid_unit_kind")
    schema = UnitResponse.model_json_schema()
    schema["$defs"]["ProposedField"]["properties"]["role"]["enum"] = list(ROLES[kind])
    if kind == "table":
        schema["properties"]["fields"]["maxItems"] = 0
        schema["properties"]["rows"]["minItems"] = 1
    else:
        schema["properties"]["rows"]["maxItems"] = 0
        schema["properties"]["fields"]["minItems"] = len(ROLES[kind])
        schema["properties"]["fields"]["maxItems"] = len(ROLES[kind])
    return schema


def _checked(unit: FrozenUnit, profile: ProcessingProfile) -> FrozenUnit:
    try:
        unit = FrozenUnit.model_validate_json(unit.model_dump_json())
        profile = ProcessingProfile.model_validate_json(profile.model_dump_json())
        if (
            profile.mode != "model"
            or unit.content.configuration_sha256 != profile.configuration_sha256
            or unit.content.conventions != profile.conventions
        ):
            raise ValueError("profile")
        return unit
    except (ValueError, TypeError, AttributeError):
        raise UnitContractError("invalid_frozen_unit") from None


def _shape(condition: bool) -> None:
    if not condition:
        raise UnitContractError("invalid_model_output", kind="schema")


def _evidence(condition: bool) -> None:
    if not condition:
        raise UnitContractError("invalid_evidence", kind="invalid_evidence")


def _decode(payload: bytes) -> Any:
    def pairs(items: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, value in items:
            if key in result:
                raise ValueError("duplicate_key")
            result[key] = value
        return result

    def constant(_: str) -> Any:
        raise ValueError("nonfinite")

    return json.loads(payload, object_pairs_hook=pairs, parse_constant=constant)


def parse_response(payload: bytes, unit: FrozenUnit, profile: ProcessingProfile) -> UnitResponse:
    unit = _checked(unit, profile)
    if unit.unit.state not in {"pending", "mapping"}:
        raise UnitContractError("unit_not_mappable")
    if not isinstance(payload, bytes) or len(payload) > profile.limits.provider_response_bytes:
        raise UnitContractError("response_limit_exceeded", kind="truncated")
    try:
        decoded = _decode(payload)
    except (ValueError, UnicodeError, RecursionError):
        raise UnitContractError("invalid_model_output", kind="syntax") from None
    try:
        response = UnitResponse.model_validate_json(encoded(decoded))
    except (ValueError, TypeError, RecursionError):
        raise UnitContractError("invalid_model_output", kind="schema") from None
    table = unit.unit.kind == "table"
    if table:
        _shape(
            not response.fields
            and bool(response.rows)
            and len(response.rows) <= profile.limits.max_document_rows
        )
        groups = tuple(row.group for row in response.rows)
        _shape(
            groups == tuple(sorted(groups)) and set(groups) == set(range(len(unit.content.groups)))
        )
        fields = tuple(f for row in response.rows for f in row.fields)
        for row in response.rows:
            _shape(tuple(f.role for f in row.fields) == unit.unit.expected_roles)
    else:
        _shape(
            not response.rows and tuple(f.role for f in response.fields) == unit.unit.expected_roles
        )
        fields = response.fields
    universe = {e.handle: e for e in unit.content.evidence}
    for row in response.rows:
        group_regions = set(unit.content.groups[row.group])
        for field in row.fields:
            for span in field.spans:
                source = universe.get(span.id)
                _evidence(
                    source is not None and (not source.primary or source.region_id in group_regions)
                )
    for field in fields:
        _evidence(bool(field.spans) == (field.status != "missing"))
        _evidence(len({(s.id, s.start, s.end) for s in field.spans}) == len(field.spans))
        for span in field.spans:
            _evidence(span.id in universe)
            source = universe[span.id]
            if span.start is None or span.end is None:
                _evidence(
                    span.start is None
                    and span.end is None
                    and field.status in {"unreadable", "ambiguous"}
                )
            else:
                _evidence(
                    source.text is not None and 0 <= span.start < span.end <= len(source.text)
                )
                if field.status == "extracted":
                    _evidence(bool((source.text or "")[span.start : span.end].strip()))
    return response


class QuotedSpan(StrictRecord):
    id: Annotated[str, Field(min_length=1, max_length=128)]
    text: Annotated[str | None, Field(max_length=MAX_PAGE_CHARACTERS)]


class QuotedField(StrictRecord):
    role: Role
    status: Literal["extracted", "missing", "unreadable", "ambiguous"]
    quotes: Annotated[tuple[QuotedSpan, ...], Field(max_length=MAX_PAGE_REGIONS)]


class QuotedRow(StrictRecord):
    group: Annotated[int, Field(ge=0)]
    fields: Annotated[tuple[QuotedField, ...], Field(max_length=4)]


class QuotedResponse(StrictRecord):
    fields: Annotated[tuple[QuotedField, ...], Field(max_length=7)]
    rows: Annotated[tuple[QuotedRow, ...], Field(max_length=MAX_DOCUMENT_ROWS)]


def quote_schema(unit: FrozenUnit) -> dict[str, Any]:
    unit = FrozenUnit.model_validate_json(unit.model_dump_json())
    schema = QuotedResponse.model_json_schema()
    schema["$defs"]["QuotedSpan"]["properties"]["id"]["enum"] = [
        e.handle for e in unit.content.evidence
    ]
    schema["$defs"]["QuotedField"]["properties"]["role"]["enum"] = list(ROLES[unit.unit.kind])
    if unit.unit.kind == "table":
        schema["properties"]["fields"]["maxItems"] = 0
        schema["properties"]["rows"]["minItems"] = 1
    else:
        schema["properties"]["rows"]["maxItems"] = 0
        for bound in ("minItems", "maxItems"):
            schema["properties"]["fields"][bound] = len(ROLES[unit.unit.kind])
    return schema


def provider_schema(unit: FrozenUnit, revision: PromptRevision = "v1") -> dict[str, Any]:
    prompt_template(revision, "initial")
    if unit.unit.kind == "document":
        raise UnitContractError("unsupported_unit_kind")
    return quote_schema(unit) if revision == "quotes-v3" else compact_schema(unit.unit.kind)


class QuoteAnchoring(StrictRecord):
    policy: Literal["extract-quote-anchors-v1"]
    unit_input_sha256: Sha256
    raw_response_sha256: Sha256
    proposal_sha256: Sha256
    proposal: UnitResponse

    @model_validator(mode="after")
    def bound_proposal(self) -> Self:
        if self.proposal_sha256 != sha(encoded(self.proposal.model_dump(mode="json"))):
            raise ValueError("quote_anchor_hash_mismatch")
        return self


def anchor_quotes(payload: bytes, unit: FrozenUnit, profile: ProcessingProfile) -> QuoteAnchoring:
    """Resolve unique literal quotes; never choose, trim, normalize or invent a match."""
    unit = _checked(unit, profile)
    if unit.unit.state not in {"pending", "mapping"}:
        raise UnitContractError("unit_not_mappable")
    if not isinstance(payload, bytes) or len(payload) > profile.limits.provider_response_bytes:
        raise UnitContractError("response_limit_exceeded", kind="truncated")
    try:
        decoded = _decode(payload)
    except (ValueError, UnicodeError, RecursionError):
        raise UnitContractError("invalid_model_output", kind="syntax") from None
    try:
        raw = QuotedResponse.model_validate_json(encoded(decoded))
    except (ValueError, TypeError, RecursionError):
        raise UnitContractError("invalid_model_output", kind="schema") from None
    universe = {e.handle: e for e in unit.content.evidence}

    def field(value: QuotedField) -> ProposedField:
        spans = []
        for quote in value.quotes:
            _evidence(quote.id in universe)
            if quote.text is None:
                start = end = None
            else:
                source = universe[quote.id].text
                _evidence(source is not None and bool(quote.text.strip()))
                assert source is not None
                start = source.find(quote.text)
                _evidence(start >= 0 and source.find(quote.text, start + 1) == -1)
                end = start + len(quote.text)
            spans.append(ProposedSpan(id=quote.id, start=start, end=end))
        return ProposedField(role=value.role, status=value.status, spans=tuple(spans))

    proposal = UnitResponse(
        fields=tuple(field(f) for f in raw.fields),
        rows=tuple(
            ProposedRow(group=r.group, fields=tuple(field(f) for f in r.fields)) for r in raw.rows
        ),
    )
    # Original status, role/group coverage, duplicate and source bounds remain authoritative.
    proposal = parse_response(encoded(proposal.model_dump(mode="json")).encode(), unit, profile)
    return QuoteAnchoring(
        policy="extract-quote-anchors-v1",
        unit_input_sha256=unit.unit.input_sha256,
        raw_response_sha256=sha(payload),
        proposal_sha256=sha(encoded(proposal.model_dump(mode="json"))),
        proposal=proposal,
    )


class PreparedRequest(StrictRecord):
    unit: FrozenUnit
    phase: Literal["initial", "repair"]
    prompt: str
    prompt_sha256: Sha256
    evidence_sha256: Sha256
    schema_sha256: Sha256
    template_sha256: Sha256
    counting_sha256: Sha256
    rendered_prompt_tokens: Annotated[int, Field(ge=0)]
    evidence_tokens: Annotated[int, Field(ge=0)]
    verified_overhead: Annotated[int, Field(ge=0)]
    output_reserve_tokens: Annotated[int, Field(gt=0)]
    failure: Failure | None

    @model_validator(mode="after")
    def bound_rendering(self) -> Self:
        revision: PromptRevision = (
            "quotes-v3"
            if self.template_sha256 == sha(prompt_template("quotes-v3", self.phase))
            else "v1"
        )
        if (
            self.prompt_sha256 != sha(self.prompt)
            or self.evidence_sha256 != sha(encoded(self.unit.content.provider_data()))
            or self.schema_sha256 != sha(encoded(provider_schema(self.unit, revision)))
            or (self.failure is None) != (self.unit.unit.state != "failed")
            or self.failure != self.unit.unit.error
        ):
            raise ValueError("request_identity_mismatch")
        return self


def prompt_template(revision: PromptRevision, phase: Literal["initial", "repair"]) -> bytes:
    if not isinstance(revision, str) or revision not in {"v1", "offsets-v2", "quotes-v3"}:
        raise UnitContractError("invalid_prompt_revision")
    if phase not in {"initial", "repair"}:
        raise UnitContractError("invalid_prompt_revision")
    name = f"{'extract' if phase == 'initial' else 'repair'}-{revision}.jinja"
    return files("extraction_workbench").joinpath("prompts", name).read_bytes()


def prepare_request(
    unit: FrozenUnit,
    profile: ProcessingProfile,
    *,
    count_tokens: Callable[[str], int],
    counting_sha256: str,
    verified_overhead: int,
    repair_output: bytes | None = None,
    repair_kind: str | None = None,
    prompt_revision: PromptRevision = "v1",
) -> PreparedRequest:
    unit = _checked(unit, profile)
    if not isinstance(counting_sha256, str) or not re.fullmatch(r"[a-f0-9]{64}", counting_sha256):
        raise UnitContractError("invalid_counting_identity")
    if unit.unit.state != "pending":
        raise UnitContractError("unit_not_pending")
    if (repair_output is None) != (repair_kind is None) or (
        repair_output is not None
        and (repair_kind not in {"syntax", "schema"} or profile.limits.shape_repairs_per_unit != 1)
    ):
        raise UnitContractError("ineligible_shape_repair")
    if repair_output is not None and (
        not isinstance(repair_output, bytes)
        or len(repair_output) > profile.limits.provider_response_bytes
    ):
        raise UnitContractError("response_limit_exceeded", kind="truncated")
    phase: Literal["initial", "repair"] = "initial" if repair_output is None else "repair"
    template = prompt_template(prompt_revision, phase)
    evidence = encoded(unit.content.provider_data())
    schema = encoded(provider_schema(unit, prompt_revision))
    prior = encoded(
        None if repair_output is None else repair_output.decode("utf-8", errors="replace")
    )
    prompt = (
        Environment(undefined=StrictUndefined, autoescape=False, keep_trailing_newline=True)
        .from_string(template.decode())
        .render(evidence=evidence, schema=schema, prior=prior, repair_kind=repair_kind)
    )
    try:
        prompt_tokens, evidence_tokens = count_tokens(prompt), count_tokens(evidence)
        if any(
            type(n) is not int or n < 0 for n in (prompt_tokens, evidence_tokens, verified_overhead)
        ):
            raise UnitContractError("invalid_token_count")
        if (
            evidence_tokens <= profile.limits.evidence_tokens_per_unit
            and evidence_tokens > prompt_tokens
        ):
            raise UnitContractError("invalid_token_count")
    except UnitContractError:
        raise
    except Exception:
        raise UnitContractError("token_count_unavailable") from None
    failure = None
    try:
        profile.limits.require_prompt_fit(
            rendered_prompt_tokens=prompt_tokens,
            verified_overhead=verified_overhead,
            evidence_tokens=evidence_tokens,
        )
    except ConfigurationError:
        over_evidence = evidence_tokens > profile.limits.evidence_tokens_per_unit
        failure = Failure(
            code="context_budget_exceeded",
            message="The complete frozen unit exceeds its declared prompt budget.",
            stage="mapping",
            document_id=unit.content.document_id,
            attempt_id=unit.content.attempt_id,
            page_number=unit.unit.primary_page,
            unit_id=unit.unit.unit_id,
            limit_name="evidence_tokens_per_unit" if over_evidence else "context_tokens",
            configured_limit=profile.limits.evidence_tokens_per_unit
            if over_evidence
            else profile.limits.context_tokens,
            observed_value=evidence_tokens
            if over_evidence
            else prompt_tokens + verified_overhead + profile.limits.output_reserve_tokens,
            retryable=False,
        )
        unit = FrozenUnit(
            unit=unit.unit.model_copy(update={"state": "failed", "error": failure}),
            content=unit.content,
        )
    return PreparedRequest(
        unit=unit,
        phase=phase,
        prompt=prompt,
        prompt_sha256=sha(prompt),
        evidence_sha256=sha(evidence),
        schema_sha256=sha(schema),
        template_sha256=sha(template),
        counting_sha256=counting_sha256,
        rendered_prompt_tokens=prompt_tokens,
        evidence_tokens=evidence_tokens,
        verified_overhead=verified_overhead,
        output_reserve_tokens=profile.limits.output_reserve_tokens,
        failure=failure,
    )
