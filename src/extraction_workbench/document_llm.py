"""Live whole-document local LLM extraction; source observation is owned by the pipeline.

No invoice label/layout mapper, gold labels, downloads, fallback or hidden semantic retries.
"""

import re
import time
from datetime import date
from pathlib import Path
from typing import Annotated, Any, Literal, cast
from uuid import uuid4, uuid5

from jinja2 import Environment, StrictUndefined
from pydantic import Field, ValidationError

from extraction_workbench.adapters.ollama import (
    LocalTokenizer,
    ModelError,
    ModelTransport,
    strict_json,
)
from extraction_workbench.config import OllamaSettings, ProcessingProfile
from extraction_workbench.contracts import (
    Attempt,
    Document,
    DocumentDateField,
    EvidenceReference,
    FieldProposal,
    Finding,
    LineItem,
    MappingUnit,
    ModelCall,
    PageObservation,
    RawSpan,
    SourceObject,
    StrictRecord,
    Usage,
)
from extraction_workbench.evidence import EvidenceResolver, ResolvedEvidence
from extraction_workbench.mapping import (
    BoundaryAnchor,
    BoundaryDecision,
    RulesCoverage,
    RulesMappingResult,
    RulesProposal,
)
from extraction_workbench.normalization import Normalizer, Role
from extraction_workbench.provider_contracts import encoded, sha

VERSION: Literal["extract-document-llm-v1"] = "extract-document-llm-v1"
QUOTE_POLICY = "extract-document-page-quotes-v2"
PROMPT = Path(__file__).with_name("prompts") / "document-v1.jinja"
HEADER = (
    "vendor_name",
    "document_number",
    "document_date",
    "currency",
    "printed_subtotal",
    "printed_tax",
    "printed_total",
)
ROW = ("description", "quantity", "unit_price", "printed_line_total")
MONEY = {"printed_subtotal", "printed_tax", "printed_total", "unit_price", "printed_line_total"}


class Quote(StrictRecord):
    page: Annotated[int, Field(ge=1, le=10)]
    text: Annotated[str, Field(min_length=1, max_length=16384)]
    occurrence: Annotated[int, Field(ge=1, le=10000)]


class ProposedField(StrictRecord):
    status: Literal["extracted", "missing", "unreadable", "ambiguous"]
    quotes: Annotated[tuple[Quote, ...], Field(max_length=64)]


class Header(StrictRecord):
    vendor_name: ProposedField
    document_number: ProposedField
    document_date: ProposedField
    currency: ProposedField
    printed_subtotal: ProposedField
    printed_tax: ProposedField
    printed_total: ProposedField


class Row(StrictRecord):
    description: ProposedField
    quantity: ProposedField
    unit_price: ProposedField
    printed_line_total: ProposedField


class Answer(StrictRecord):
    document_type: Literal["invoice", "quotation", "unsupported", "multiple_documents"]
    document_type_quotes: Annotated[tuple[Quote, ...], Field(max_length=64)]
    pages_read: Annotated[tuple[int, ...], Field(min_length=1, max_length=10)]
    fields: Header
    line_items: Annotated[tuple[Row, ...], Field(max_length=1000)]


def source_segments(pages: tuple[PageObservation, ...]) -> list[dict[str, Any]]:
    """Join nearby words into geometric runs while preserving exact original-span mappings."""
    segments: list[dict[str, Any]] = []
    for page in pages:
        bands: list[list[Any]] = []
        for region in sorted(
            page.regions, key=lambda r: (r.canonical_bbox.y0, r.canonical_bbox.x0)
        ):
            box = region.canonical_bbox
            height = box.y1 - box.y0
            matches = [
                b
                for b in bands
                if abs(
                    (box.y0 + box.y1) / 2 - (b[0].canonical_bbox.y0 + b[0].canonical_bbox.y1) / 2
                )
                <= 0.45 * min(height, b[0].canonical_bbox.y1 - b[0].canonical_bbox.y0)
            ]
            if matches:
                matches[0].append(region)
            else:
                bands.append([region])
        for band in bands:
            current: dict[str, Any] | None = None
            previous = None
            for region in sorted(band, key=lambda r: r.canonical_bbox.x0):
                box = region.canonical_bbox
                join = (
                    current is not None
                    and previous is not None
                    and region.text is not None
                    and current["text"] is not None
                    and box.x0 - previous.canonical_bbox.x1
                    <= 1.5
                    * min(
                        box.y1 - box.y0,
                        previous.canonical_bbox.y1 - previous.canonical_bbox.y0,
                    )
                )
                if not join:
                    current = dict(
                        id=f"e{len(segments)}",
                        page=page.page_number,
                        box=[box.x0, box.y0, box.x1, box.y1],
                        text=region.text,
                        parts=[],
                    )
                    segments.append(current)
                    offset = 0
                else:
                    assert current is not None
                    current["text"] += " "
                    offset = len(current["text"])
                    current["text"] += region.text
                    current["box"][1] = min(current["box"][1], box.y0)
                    current["box"][2] = max(current["box"][2], box.x1)
                    current["box"][3] = max(current["box"][3], box.y1)
                assert current is not None
                current["parts"].append((page, region, offset, offset + len(region.text or "")))
                previous = region
    assert sum(len(s["parts"]) for s in segments) == sum(len(p.regions) for p in pages)
    return segments


def source_data(pages: tuple[PageObservation, ...]) -> list[dict[str, Any]]:
    return [{k: v for k, v in s.items() if k != "parts"} for s in source_segments(pages)]


def reading_lines(evidence: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Geometric reading context only: retain every original handle/text, never assign roles."""
    result = []
    for number in sorted({e.get("page", 1) for e in evidence}):
        entries = [e for e in evidence if e.get("page", 1) == number]
        bands: list[list[dict[str, Any]]] = []
        for entry in sorted(
            entries, key=lambda e: (e.get("box", [0, 0, 1, 1])[1], e.get("box", [0, 0, 1, 1])[0])
        ):
            box = entry.get("box", [0, 0, 1, 1])
            center, height = (box[1] + box[3]) / 2, max(box[3] - box[1], 0.000001)
            matches = [
                b
                for b in bands
                if abs(
                    center
                    - (b[0].get("box", [0, 0, 1, 1])[1] + b[0].get("box", [0, 0, 1, 1])[3]) / 2
                )
                <= 0.45
                * min(
                    height,
                    max(
                        b[0].get("box", [0, 0, 1, 1])[3] - b[0].get("box", [0, 0, 1, 1])[1],
                        0.000001,
                    ),
                )
            ]
            if matches:
                matches[0].append(entry)
            else:
                bands.append([entry])
        result.append(
            dict(
                page=number,
                lines=[
                    [
                        [e["id"], e["text"]]
                        for e in sorted(b, key=lambda e: e.get("box", [0, 0, 1, 1])[0])
                    ]
                    for b in bands
                ],
            )
        )
    assert sum(len(line) for page in result for line in page["lines"]) == len(evidence)
    return result


def output_schema(handles: list[str]) -> dict[str, Any]:
    schema = Answer.model_json_schema()
    # Quotes are anchored by exact text, declared page and explicit occurrence, never model IDs.
    return schema


def prepare_input(
    profile: ProcessingProfile, evidence: list[dict[str, Any]], tokenizer: Any = None
) -> dict[str, Any]:
    tokenizer = tokenizer if tokenizer is not None else LocalTokenizer.load(profile)
    assert isinstance(profile.model, OllamaSettings)
    schema = output_schema([e["id"] for e in evidence])
    source = encoded(reading_lines(evidence))
    bare = (
        Environment(undefined=StrictUndefined, autoescape=False)
        .from_string(PROMPT.read_text())
        .render(schema=encoded(schema), evidence=source)
    )
    prompt = tokenizer.wrap(bare)
    count = tokenizer.count(prompt)
    try:
        profile.limits.require_prompt_fit(
            rendered_prompt_tokens=count,
            verified_overhead=0,
            evidence_tokens=tokenizer.count(source),
        )
    except ValueError:
        raise ModelError("context_budget_exceeded") from None
    body = dict(
        model=profile.model.model_tag,
        prompt=prompt,
        raw=True,
        stream=False,
        think=False,
        format=schema,
        options=dict(
            num_ctx=profile.limits.context_tokens,
            num_predict=profile.limits.output_reserve_tokens,
            temperature=0.0,
        ),
        keep_alive="5m",
    )
    return dict(
        request=body,
        prompt_sha256=sha(prompt),
        schema_sha256=sha(encoded(schema)),
        input_tokens=count,
        evidence_tokens=tokenizer.count(source),
    )


def generate(
    profile: ProcessingProfile, evidence: list[dict[str, Any]], deadline: float
) -> dict[str, Any]:
    """Owned-worker generation. Every bounded response is returned for durable host inspection."""
    record: dict[str, Any] = {
        "error_code": None,
        "response": None,
        "usage": {"input_tokens": None, "output_tokens": None},
    }
    start = time.monotonic()
    try:
        tokenizer = LocalTokenizer.load(profile)
        prepared = prepare_input(profile, evidence, tokenizer)
        record.update(prepared)
        body, count = prepared["request"], prepared["input_tokens"]
        with ModelTransport(profile) as transport:
            identity = transport.identify(tokenizer, deadline=deadline)
            profile.limits.require_prompt_fit(
                rendered_prompt_tokens=count,
                verified_overhead=identity.backend_extra_tokens,
                evidence_tokens=tokenizer.count(encoded(reading_lines(evidence))),
            )
            record["identity"] = identity.model_dump(mode="json")
            wire = transport._bytes("POST", "/api/generate", body, deadline)
            record["wire"] = wire.decode("utf-8")
            raw = strict_json(wire)
            if not isinstance(raw, dict):
                raise ModelError("model_protocol_error")
            record["response"] = raw.get("response")
            record["finish_reason"] = raw.get("done_reason")
            record["usage"] = dict(
                input_tokens=raw.get("prompt_eval_count"), output_tokens=raw.get("eval_count")
            )
            if raw.get("thinking") or any(
                t in str(raw.get("response", "")) for t in ("<think>", "</think>")
            ):
                record.pop("wire", None)
                record["response"] = None
                raise ModelError("unexpected_reasoning")
            if raw.get("model") != identity.model_tag or raw.get("done") is not True:
                raise ModelError("model_protocol_error")
            usage = Usage.model_validate(record["usage"])
            if (
                raw.get("done_reason") == "length"
                or (usage.output_tokens or 0) >= profile.limits.output_reserve_tokens
            ):
                raise ModelError("output_truncated")
            if (
                raw.get("done_reason") != "stop"
                or usage.input_tokens != count + identity.backend_extra_tokens
                or usage.output_tokens is None
            ):
                raise ModelError("model_incompatible")
    except ModelError as error:
        record["error_code"] = error.code
    except ValueError:
        record["error_code"] = (
            "context_budget_exceeded" if "request" not in record else "invalid_model_output"
        )
    except Exception:
        record["error_code"] = "model_unavailable"
    record["duration"] = time.monotonic() - start
    return record


def freeze(attempt: Attempt, pages: tuple[PageObservation, ...]) -> MappingUnit:
    if not pages or any(
        p.state != "observed" or p.attempt_id != attempt.attempt_id or not p.regions for p in pages
    ):
        raise ModelError("incomplete_source_coverage")
    return MappingUnit(
        unit_id=uuid4(),
        attempt_id=attempt.attempt_id,
        primary_page=1,
        page_numbers=tuple(p.page_number for p in pages),
        kind="document",
        expected_roles=HEADER + ROW,
        primary_region_ids=tuple(r.region_id for p in pages for r in p.regions),
        primary_token_ids=tuple(t.token_id for p in pages for t in p.tokens),
        context_token_ids=(),
        input_sha256=sha(encoded(source_data(pages))),
        state="pending",
        error=None,
    )


def interpret(
    payload: str,
    source: SourceObject,
    document: Document,
    attempt: Attempt,
    pages: tuple[PageObservation, ...],
    profile: ProcessingProfile,
    unit: MappingUnit,
    call: ModelCall,
) -> RulesMappingResult:
    """No role guessing: field roles and rows come exclusively from the model response."""
    try:
        answer = Answer.model_validate_json(encoded(strict_json(payload)))
    except (ValueError, TypeError, ValidationError):
        raise ModelError("invalid_model_output") from None
    if answer.pages_read != tuple(p.page_number for p in pages):
        raise ModelError("incomplete_source_coverage")
    if answer.document_type in {"unsupported", "multiple_documents"}:
        raise ModelError(
            "multiple_documents"
            if answer.document_type == "multiple_documents"
            else "unclassifiable_document"
        )
    if len(answer.line_items) > profile.limits.max_document_rows:
        raise ModelError("response_limit_exceeded")
    universe = {s["id"]: s for s in source_segments(pages)}
    resolver = EvidenceResolver(source, document, attempt, pages)
    normalizer = Normalizer(profile.conventions, profile.limits)
    findings: list[Finding] = []

    def resolve(quotes: tuple[Quote, ...], role: str) -> tuple[ResolvedEvidence, ...]:
        result = []
        seen = set()
        for quote in quotes:
            key = (quote.page, quote.text, quote.occurrence)
            if key in seen or quote.text is None or not quote.text.strip():
                raise ModelError("invalid_evidence")
            seen.add(key)
            matches = [
                segment
                for segment in universe.values()
                if segment["page"] == quote.page
                and segment["text"] is not None
                and segment["text"].count(quote.text) == 1
            ]
            if len(matches) < quote.occurrence:
                raise ModelError("invalid_evidence")
            segment = matches[quote.occurrence - 1]
            if quote.text is not None:
                text = segment["text"]
                if not quote.text.strip() or text is None or text.count(quote.text) != 1:
                    raise ModelError("invalid_evidence")
                offset = text.index(quote.text)
                limit = offset + len(quote.text)
            else:
                offset, limit = 0, len(segment["text"] or "")
            for p, r, start, end in segment["parts"]:
                if quote.text is not None and (end <= offset or start >= limit):
                    continue
                span = (
                    None
                    if quote.text is None
                    else RawSpan(start=max(offset, start) - start, end=min(limit, end) - start)
                )
                ref = EvidenceReference(
                    document_sha256=source.content_sha256,
                    attempt_id=attempt.attempt_id,
                    observation_id=p.observation_id,
                    page_number=p.page_number,
                    region_id=r.region_id,
                    token_ids=(),
                    raw_span=span,
                    method=cast(Literal["native", "paddleocr", "tesseract"], p.method),
                    unit_id=unit.unit_id,
                    call_id=call.call_id,
                )
                result.append(resolve_document_reference(resolver, ref, unit, call, role))
        return tuple(result)

    def normalize(role: str, field: ProposedField, currency: Any = None) -> FieldProposal:
        if (field.status == "missing") != (not field.quotes):
            raise ModelError("invalid_evidence")
        if field.status == "extracted" and any(q.text is None for q in field.quotes):
            raise ModelError("invalid_evidence")
        sources = resolve(field.quotes, role)
        # Text fragments form one logical selected value, not conflicting occurrences.
        if role in {"vendor_name", "description"} and len(sources) > 1:
            first = normalizer.normalize(
                cast(Role, role), (sources[0],), coverage_complete=True
            ).field
            raw = " ".join(s.raw_text or "" for s in sources)
            if len(raw) > (
                profile.limits.max_vendor_characters
                if role == "vendor_name"
                else profile.limits.max_description_characters
            ):
                raise ModelError("original_text_limit_exceeded")
            return type(first).model_validate(
                {
                    **first.model_dump(),
                    "value": raw if field.status == "extracted" else None,
                    "status": field.status,
                    "raw_text": raw,
                    "evidence": tuple(s.reference for s in sources),
                    "normalization_rule": VERSION + "/text-fragments",
                }
            )
        result = normalizer.normalize(
            cast(Role, role),
            sources,
            coverage_complete=True,
            unreadable=field.status == "unreadable",
            currency=currency if role in MONEY else None,
        )
        value = result.field
        # Explicit lexical date conversion; this is independent of invoice labels/layout.
        if role == "document_date" and field.status == "extracted" and value.status == "ambiguous":
            months = (
                "januari februari mars april maj juni juli augusti "
                "september oktober november december"
            ).split()
            match = re.fullmatch(
                r"(\d{1,2})\s+([a-zåäö]+)\s+(\d{4})", (value.raw_text or "").lower()
            )
            if match and match[2] in months:
                try:
                    iso = date(int(match[3]), months.index(match[2]) + 1, int(match[1])).isoformat()
                    value = DocumentDateField.model_validate(
                        {
                            **value.model_dump(),
                            "value": iso,
                            "status": "extracted",
                            "normalization_rule": VERSION + "/swedish-month",
                        }
                    )
                except ValueError:
                    pass
        if field.status == "ambiguous" and value.status == "extracted":
            value = type(value).model_validate(
                {**value.model_dump(), "status": "ambiguous", "value": None}
            )
        if value.status in {"ambiguous", "unreadable"}:
            findings.extend(result.findings)
        return value

    currency_field = normalize("currency", answer.fields.currency)
    currency_sources = resolve(answer.fields.currency.quotes, "currency")
    # 'kronor' is not a unique global currency: preserve uncertainty rather than guess SEK.
    currency_result = normalizer.normalize("currency", currency_sources, coverage_complete=True)
    currency_result = currency_result.model_copy(update={"field": currency_field})
    fields = {
        role: normalize(role, getattr(answer.fields, role), currency_result)
        for role in HEADER
        if role != "currency"
    }
    fields["currency"] = currency_field
    rows = []
    for n, row in enumerate(answer.line_items):
        values = {role: normalize(role, getattr(row, role), currency_result) for role in ROW}
        refs = tuple(dict.fromkeys(ref for f in values.values() for ref in f.evidence))
        if not refs:
            raise ModelError("invalid_evidence")
        rows.append(
            LineItem.model_validate(
                dict(
                    row_id=uuid5(attempt.attempt_id, f"{VERSION}/{n}"),
                    source_order=n,
                    page_numbers=tuple(sorted({r.page_number for r in refs})),
                    evidence=refs,
                    **{role: value.model_dump() for role, value in values.items()},
                )
            )
        )
    row_anchors = [
        frozenset((r.observation_id, r.region_id, r.raw_span) for r in row.evidence) for row in rows
    ]
    if len(set(row_anchors)) != len(row_anchors):
        raise ModelError("invalid_evidence")
    type_sources = resolve(answer.document_type_quotes, "document_number")
    if not type_sources or any(s.raw_text is None for s in type_sources):
        raise ModelError("invalid_evidence")
    type_refs = tuple(
        s.reference.model_copy(update={"unit_id": None, "call_id": None}) for s in type_sources
    )
    for ref in type_refs:
        resolver.resolve(ref)
    boundary = BoundaryDecision(
        policy_version="extract-document-llm-boundary-v1",
        document_type=cast(Literal["invoice", "quotation"], answer.document_type),
        document_number=fields["document_number"].value,
        anchors=(
            BoundaryAnchor(
                kind="type",
                document_type=cast(Literal["invoice", "quotation"], answer.document_type),
                document_number=None,
                page_index=None,
                page_total=None,
                evidence=type_refs,
            ),
        ),
        page_links=(),
        diagnostics=(),
        failure=None,
    )
    coverage = tuple(
        RulesCoverage(
            observation_id=p.observation_id,
            page_number=p.page_number,
            region_id=r.region_id,
            token_ids=tuple(t.token_id for t in p.tokens if t.region_id == r.region_id),
            purpose="context",
        )
        for p in pages
        for r in p.regions
    )
    return RulesMappingResult(
        rules_version=VERSION,
        configuration_sha256=profile.configuration_sha256,
        pipeline_id=attempt.version_manifest.pipeline_id,
        source_sha256=source.content_sha256,
        document_id=document.document_id,
        attempt_id=attempt.attempt_id,
        boundary=boundary,
        proposal=RulesProposal.model_validate(
            dict(
                line_items=tuple(rows),
                **{role: value.model_dump() for role, value in fields.items()},
            )
        ),
        coverage=coverage,
        findings=tuple(findings),
        failure=None,
    )


def resolve_document_reference(
    resolver: EvidenceResolver,
    ref: EvidenceReference,
    unit: MappingUnit,
    call: ModelCall,
    role: str,
) -> ResolvedEvidence:
    if (
        unit.kind != "document"
        or unit.state not in {"mapping", "mapped"}
        or unit.attempt_id != ref.attempt_id
        or ref.unit_id != unit.unit_id
        or ref.call_id != call.call_id
        or call.unit_id != unit.unit_id
        or call.error is not None
        or call.unit_input_sha256 != unit.input_sha256
        or call.response_artifact_id is None
        or role not in unit.expected_roles
        or ref.region_id not in unit.primary_region_ids
        or ref.page_number not in unit.page_numbers
        or not set(ref.token_ids) <= set(unit.primary_token_ids)
    ):
        raise ModelError("invalid_evidence")
    # Membership is checked above; the shared resolver still verifies source/attempt/page,
    # exact spans, tokens and actual geometry. No audited observation code changes.
    return resolver._resolve(ref)
