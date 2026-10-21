"""Exact quote anchoring contracts with synthetic source units; no native provider."""

import json

import pytest
from test_model_transport import profile

from extraction_workbench.adapters.ollama import probe_unit
from extraction_workbench.provider_contracts import (
    ROLES,
    UnitContractError,
    anchor_quotes,
    compact_schema,
    encoded,
    quote_schema,
    sha,
)


def unit(text="Code: ZX-8"):
    p = profile()
    return p, probe_unit("header", p, "quote-anchor-test", texts=(text,))


def payload(text="ZX-8", handle="e0", status="extracted"):
    fields = [dict(role=r, status="missing", quotes=[]) for r in ROLES["header"]]
    fields[0].update(status=status, quotes=[dict(id=handle, text=text)])
    return dict(fields=fields, rows=[])


def anchor(data, u, p):
    return anchor_quotes(encoded(data).encode(), u, p)


def test_unique_exact_match_constructs_source_bound_half_open_offsets():
    p, u = unit()
    raw = encoded(payload()).encode()
    result = anchor_quotes(raw, u, p)
    assert result.policy == "extract-quote-anchors-v1"
    assert result.unit_input_sha256 == u.unit.input_sha256
    assert result.raw_response_sha256 == sha(raw)
    assert result.proposal_sha256 == sha(encoded(result.proposal.model_dump(mode="json")))
    span = result.proposal.fields[0].spans[0]
    assert (span.id, span.start, span.end) == ("e0", 6, 10)
    assert u.content.evidence[0].text[span.start : span.end] == "ZX-8"
    assert "start" not in json.loads(raw)["fields"][0]["quotes"][0]


@pytest.mark.parametrize(
    "source,quote,offsets",
    [
        ("Tag: Åβ", "Åβ", (5, 7)),
        ("Tag: A\u030a", "A\u030a", (5, 7)),
        ("Note: <script>", "<script>", (6, 14)),
        ("Code: ZX-8", " ZX-8", (5, 10)),
        ("Code:  ZX-8  .", "ZX-8  .", (7, 14)),
        ("ZX-8", "ZX-8", (0, 4)),
    ],
)
def test_exact_unicode_punctuation_spaces_and_boundaries(source, quote, offsets):
    p, u = unit(source)
    span = anchor(payload(quote), u, p).proposal.fields[0].spans[0]
    assert (span.start, span.end) == offsets


@pytest.mark.parametrize(
    "source,quote",
    [
        ("Code: ZX-8", "zx-8"),
        ("Code: ZX-8", "ZX8"),
        ("Code: ZX-8", " ZX-8 "),
        ("Code: ZX-8", "absent"),
        ("Tag: A\u030a", "Å"),
        ("Code: ZX-8", ""),
        ("Code: ZX-8", " "),
        ("ZX-8 / ZX-8", "ZX-8"),
        ("aaa", "aa"),
    ],
)
def test_absent_empty_normalized_or_multiple_matches_are_not_repaired(source, quote):
    p, u = unit(source)
    with pytest.raises(UnitContractError, match="invalid_evidence") as error:
        anchor(payload(quote), u, p)
    assert error.value.kind == "invalid_evidence"


@pytest.mark.parametrize("handle", ["s0", "e1", "../e0", "E0"])
def test_foreign_handles_cannot_be_remapped(handle):
    p, u = unit()
    with pytest.raises(UnitContractError, match="invalid_evidence"):
        anchor(payload(handle=handle), u, p)


@pytest.mark.parametrize("status", ["unreadable", "ambiguous"])
def test_required_nullable_text_supports_region_reference_only_for_uncertain_status(status):
    p, u = unit()
    result = anchor(payload(None, status=status), u, p)
    assert result.proposal.fields[0].status == status
    assert result.proposal.fields[0].spans[0].start is None
    assert result.proposal.fields[0].spans[0].end is None


@pytest.mark.parametrize("status", ["missing", "extracted"])
def test_null_quote_does_not_invent_extracted_text_or_missing_evidence(status):
    p, u = unit()
    with pytest.raises(UnitContractError, match="invalid_evidence"):
        anchor(payload(None, status=status), u, p)


@pytest.mark.parametrize(
    "fault",
    [
        "missing_text",
        "start",
        "coordinates",
        "value",
        "duplicate_quote",
        "duplicate_key",
        "malformed",
        "wrong_role",
        "null_quotes",
        "extra_row",
    ],
)
def test_strict_raw_shape_and_duplicate_references(fault):
    p, u = unit()
    data = payload()
    if fault == "missing_text":
        data["fields"][0]["quotes"][0].pop("text")
    elif fault in {"start", "coordinates", "value"}:
        data["fields"][0]["quotes"][0][fault] = 0
    elif fault == "duplicate_quote":
        data["fields"][0]["quotes"] *= 2
    elif fault == "wrong_role":
        data["fields"][0]["role"] = "currency"
    elif fault == "null_quotes":
        data["fields"][0]["quotes"] = None
    elif fault == "extra_row":
        data["rows"] = [dict(group=0, fields=[])]
    raw = encoded(data).encode()
    if fault == "duplicate_key":
        raw = b'{"fields":[],"fields":[],"rows":[]}'
    elif fault == "malformed":
        raw = b"{"
    with pytest.raises(UnitContractError):
        anchor_quotes(raw, u, p)


def test_dynamic_schema_enum_is_exactly_complete_supplied_universe_and_legacy_unchanged():
    p = profile()
    u = probe_unit("header", p, "enum")
    before = sha(encoded(compact_schema("header")))
    schema = quote_schema(u)
    assert schema["$defs"]["QuotedSpan"]["properties"]["id"]["enum"] == [
        e.handle for e in u.content.evidence
    ]
    assert schema["$defs"]["QuotedSpan"]["required"] == ["id", "text"]
    assert schema["$defs"]["QuotedSpan"]["additionalProperties"] is False
    assert schema["$defs"]["QuotedField"]["properties"]["role"]["enum"] == list(ROLES["header"])
    assert sha(encoded(compact_schema("header"))) == before


def test_legitimate_identical_rows_remain_distinct_and_cross_group_refs_fail():
    p = profile()
    u = probe_unit("table", p, "two-identical-quotes")
    rows = []
    for n in range(2):
        rows.append(
            dict(
                group=n,
                fields=[
                    dict(role=r, status="extracted", quotes=[dict(id=f"e{n}", text=t)])
                    for r, t in zip(ROLES["table"], ("Bolt", "2", "3.00", "6.00"), strict=True)
                ],
            )
        )
    data = dict(fields=[], rows=rows)
    result = anchor(data, u, p)
    assert len(result.proposal.rows) == 2
    assert result.proposal.rows[0].fields[0].spans[0].id == "e0"
    assert result.proposal.rows[1].fields[0].spans[0].id == "e1"
    rows[1]["fields"][0]["quotes"][0]["id"] = "e0"
    with pytest.raises(UnitContractError, match="invalid_evidence"):
        anchor(data, u, p)


def test_anchor_hash_cannot_be_changed_independently_of_proposal():
    p, u = unit()
    result = anchor(payload(), u, p)
    changed = result.model_dump(mode="json")
    changed["proposal"]["fields"][0]["spans"][0]["start"] = 0
    with pytest.raises(ValueError):
        type(result).model_validate_json(encoded(changed))


def test_non_unique_amount_within_one_handle_is_not_first_match_selected():
    p, u = unit("Unit 3.00 Total 3.00")
    with pytest.raises(UnitContractError, match="invalid_evidence"):
        anchor(payload("3.00"), u, p)
