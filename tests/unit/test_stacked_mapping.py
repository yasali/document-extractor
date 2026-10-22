"""Independent printed layouts for T041; no evaluation labels or provider calls."""

from collections import Counter
from uuid import uuid4

import pytest
from test_row_continuation import item, profile, snapshot, split_pages, table
from test_rules_mapping import document_lines

from extraction_workbench.evidence import EvidenceResolver
from extraction_workbench.mapping import RulesMapper, RulesMappingError


def layout(*, tax="0.00", total="999.00", date="03/04/2026", footer=True):
    lines = (
        [
            ("Invoice", 420, 20),
            ("North Workshop Partners", 30, 20),
            ("Document no.", 30, 65),
            ("DOC-814", 30, 80),
            ("Date", 30, 110),
            (date, 30, 125),
            ("Currency", 250, 110),
            ("USD", 250, 125),
        ]
        + table(180)
        + item(210)
        + item(240)
    )
    lines += [("Subtotal", 300, 280), ("28.00", 420, 280)]
    if tax is not None:
        lines += [("Tax", 300, 305), (tax, 420, 305)]
    lines += [("Total", 300, 330), (total, 420, 330)]
    if footer:
        lines += [("Please retain this document", 30, 370)]
    return lines


def run(*pages, selected=None):
    selected = selected or profile()
    saved = snapshot(*pages, selected=selected)
    return RulesMapper(selected, native_layout="stacked-v1").map(*saved), saved


def test_stacked_fields_preserve_source_meaning_and_all_regions():
    result, saved = run(layout())
    assert result.mapped, result.failure
    proposal = result.proposal
    assert result.rules_version == "extract-stacked-native-rules-v1"
    assert result.boundary.policy_version == "extract-boundary-label-pair-v3"
    assert proposal.vendor_name.value == "North Workshop Partners"
    assert proposal.document_number.value == "DOC-814"
    assert proposal.document_date.status == "ambiguous" and proposal.document_date.value is None
    assert proposal.currency.value == "USD"
    assert proposal.printed_tax.value == "0.00"
    assert proposal.printed_total.value == "999.00"  # Printed, not calculated.
    assert len(proposal.line_items) == 2
    assert [row.description.value for row in proposal.line_items] == ["Bolt", "Bolt"]
    assert len({row.row_id for row in proposal.line_items}) == 2
    assert Counter(c.region_id for c in result.coverage) == Counter(
        r.region_id for p in saved[3] for r in p.regions
    )
    assert {f.code for f in result.findings} >= {
        "inferred_supplier_heading",
        "unmapped_source_context",
        "stacked_field_association",
    }
    resolver = EvidenceResolver(*saved)
    for field in proposal.fields():
        for ref in field.evidence:
            assert resolver.resolve(ref).raw_text
    assert proposal.printed_total.raw_text == "999.00"


def test_default_still_rejects_and_legacy_inline_is_preserved():
    saved = snapshot(layout())
    assert not RulesMapper(profile()).map(*saved).mapped
    result, _ = run(document_lines())
    assert result.mapped and result.proposal.vendor_name.value == "ACME Tools"
    assert result.proposal.printed_total.value == "999.00"


@pytest.mark.parametrize(
    "tax,status,value",
    [(None, "missing", None), ("0.00", "extracted", "0.00"), ("\ufffd", "unreadable", None)],
)
def test_tax_statuses(tax, status, value):
    result, _ = run(layout(tax=tax))
    assert result.mapped, result.failure
    assert (result.proposal.printed_tax.status, result.proposal.printed_tax.value) == (
        status,
        value,
    )


def test_competing_values_are_not_resolved_by_parseability():
    lines = layout()
    lines += [("not-a-date", 30, 142)]
    result, _ = run(lines)
    assert not result.mapped and result.failure.code == "ambiguous_field_pair"


def test_competing_supplier_headings_reject():
    lines = layout() + [("Another Supplier Group", 30, 40)]
    result, _ = run(lines)
    assert not result.mapped and result.failure.code == "ambiguous_supplier_heading"


@pytest.mark.parametrize(
    "text", ["Discount 3.00", "Extra tax payable", "Charge: payable", "Invoice INV-999"]
)
def test_unknown_field_or_second_document_not_hidden_as_context(text):
    result, _ = run(layout() + [(text, 30, 395)])
    assert not result.mapped


def test_unpaired_label_does_not_become_missing_value():
    result, _ = run([p for p in layout() if p[0] != "USD"])
    assert not result.mapped and result.failure.code == "unresolved_field_value"


def test_value_cannot_be_claimed_by_two_labels():
    lines = [p for p in layout() if p[0] not in {"Tax", "0.00", "Total", "999.00"}]
    lines += [("Tax", 30, 305), ("Total", 50, 305), ("19.00", 50, 320)]
    result, _ = run(lines)
    assert not result.mapped


def test_identical_repeated_page_rows_stay_distinct():
    first = layout(footer=False) + [("Page 1 of 2", 30, 400)]
    second = [("Invoice DOC-814", 30, 20)] + table(180) + item(210) + [("Page 2 of 2", 30, 400)]
    result, _ = run(first, second)
    assert result.mapped, result.failure
    assert len(result.proposal.line_items) == 3
    assert [r.source_order for r in result.proposal.line_items] == [0, 1, 2]
    assert [r.page_numbers for r in result.proposal.line_items] == [(1,), (1,), (2,)]


def test_existing_explicit_cross_page_continuation():
    result, _ = run(*split_pages())
    assert result.mapped, result.failure
    assert result.proposal.line_items[-1].page_numbers == (1, 2)


def test_foreign_attempt_rejected():
    saved = snapshot(layout())
    bad = saved[3][0].model_copy(update={"attempt_id": uuid4()})
    with pytest.raises(RulesMappingError, match="invalid_evidence"):
        RulesMapper(profile(), native_layout="stacked-v1").map(*saved[:3], (bad,))


def test_limits_inclusive_and_overflow():
    result, _ = run(layout(), selected=profile(max_document_rows=2))
    assert result.mapped
    result, _ = run(layout(), selected=profile(max_document_rows=1))
    assert not result.mapped and result.failure.limit_name == "max_document_rows"


def test_unknown_layout_policy_rejected():
    with pytest.raises(RulesMappingError, match="invalid_rules_profile"):
        RulesMapper(profile(), native_layout="unknown")


@pytest.mark.parametrize(
    "x,y,accepted", [(250, 150, True), (270, 150, True), (271, 150, False), (250, 151, False)]
)
def test_pair_geometric_inclusive_edges(x, y, accepted):
    lines = [
        (text, x if text == "USD" else left, y if text == "USD" else top)
        for text, left, top in layout()
    ]
    result, _ = run(lines)
    assert result.mapped is accepted


def test_shared_value_between_vertical_labels_rejects():
    lines = [p for p in layout() if p[0] not in {"Tax", "0.00", "Total", "999.00"}]
    lines += [("Tax", 30, 300), ("Total", 30, 320), ("19.00", 30, 335)]
    result, _ = run(lines)
    assert not result.mapped and result.failure.code == "ambiguous_field_pair"


def test_ambiguous_currency_is_not_guessed_from_profile():
    result, _ = run([(text if text != "USD" else "$", x, y) for text, x, y in layout()])
    assert result.mapped, result.failure
    assert result.proposal.currency.value is None
    assert result.proposal.currency.status == "ambiguous"


def test_no_match_does_not_suppress_unlabelled_supplier_text():
    result, _ = run(
        [(text if text != "North Workshop Partners" else "Solo", x, y) for text, x, y in layout()]
    )
    assert not result.mapped and result.failure.code == "unsupported_content"


def test_second_supplier_is_not_chosen_when_first_is_explicit():
    lines = [
        (text if text != "North Workshop Partners" else "Vendor: Known Trading", x, y)
        for text, x, y in layout()
    ]
    lines += [("Another Business Group", 30, 40)]
    result, _ = run(lines)
    assert not result.mapped


def test_unknown_prose_inside_table_stays_an_unresolved_row():
    result, _ = run(layout() + [("Unresolved item description", 30, 260)])
    assert not result.mapped and result.failure.code == "unresolved_row_boundary"


def test_different_source_identity_rejected():
    saved = snapshot(layout())
    source = saved[0].model_copy(update={"content_sha256": "e" * 64})
    with pytest.raises(RulesMappingError, match="invalid_evidence"):
        RulesMapper(profile(), native_layout="stacked-v1").map(source, *saved[1:])


def test_wrong_page_membership_rejected():
    saved = snapshot(layout())
    page = saved[3][0].model_copy(update={"page_number": 2})
    with pytest.raises(RulesMappingError, match="invalid_evidence"):
        RulesMapper(profile(), native_layout="stacked-v1").map(*saved[:3], (page,))
