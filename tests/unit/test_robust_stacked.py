"""Independent structure regressions for the explicitly selected stacked-v2 policy."""

import pytest
from test_row_continuation import snapshot
from test_stacked_mapping import layout

from extraction_workbench.mapping import RulesMapper


def run(lines):
    saved = snapshot(lines)
    return RulesMapper(
        __import__("test_row_continuation").profile(), native_layout="stacked-v2"
    ).map(*saved)


def test_label_without_value_is_unreadable_and_never_calculated():
    r = run([x for x in layout() if x[0] != "999.00"])
    assert r.mapped, r.failure
    assert r.proposal.printed_total.status == "unreadable"
    assert r.proposal.printed_total.value is None
    assert r.proposal.printed_total.evidence
    assert any(f.code == "unreadable_labelled_value" for f in r.findings)


def test_next_field_label_is_not_a_competing_document_number():
    lines = [(t, x, 98 if t == "Date" else y) for t, x, y in layout()]
    r = run(lines)
    assert r.mapped, r.failure
    assert r.proposal.document_number.value == "DOC-814"
    assert r.boundary.policy_version == "extract-boundary-label-pair-v4"


def test_nearby_real_competing_number_still_rejects():
    r = run(layout() + [("OTHER-815", 30, 95)])
    assert not r.mapped


@pytest.mark.parametrize("y,expected", [(760, True), (260, False)])
def test_footer_context_requires_bottom_margin_page_marker(y, expected):
    lines = layout(footer=False) + [("Generic purchasing document", 30, y), ("Page 1 of 1", 450, y)]
    r = run(lines)
    assert r.mapped is expected


def test_unpaired_currency_remains_failure():
    r = run([x for x in layout() if x[0] != "USD"])
    assert not r.mapped and r.failure.code == "unresolved_field_value"


@pytest.mark.parametrize("glyphs", ["l|l||", "|IIIIIIII|", "|||||||", "||"])
def test_masked_total_glyphs_are_unreadable_with_raw_source(glyphs):
    r = run([(glyphs if t == "999.00" else t, x, y) for t, x, y in layout()])
    assert r.mapped, r.failure
    total = r.proposal.printed_total
    assert total.status == "unreadable" and total.value is None
    assert total.raw_text == glyphs and total.evidence


def test_unrelated_invalid_total_stays_ambiguous():
    r = run([("not-a-number" if t == "999.00" else t, x, y) for t, x, y in layout()])
    assert r.mapped, r.failure
    assert r.proposal.printed_total.status == "ambiguous"
