"""Opt-in source association, independent of corpus answers and actual OCR/model execution."""

import pytest
from test_document_boundary import snapshot

from extraction_workbench.evidence import EvidenceResolver
from extraction_workbench.mapping import (
    BOUNDARY_VERSION,
    LABEL_PAIR_VERSION,
    VERTICAL_PAIR_VERSION,
    BoundaryError,
    check_document_boundary,
)


def split_page(value="INV-29", *, extra=(), heading="Invoice"):
    return [(heading, 40.0, 40.0), ("Document no.", 40.0, 65.0), (value, 240.0, 65.0), *extra]


@pytest.mark.parametrize("method,words", [("native", True), ("paddleocr", False)])
def test_only_explicit_policy_pairs_unique_label_and_value_with_original_evidence(method, words):
    records = snapshot(split_page(), method=method, words=words)
    old = check_document_boundary(*records)
    assert old.policy_version == BOUNDARY_VERSION and not old.accepted
    new = check_document_boundary(*records, policy=LABEL_PAIR_VERSION)
    assert new.accepted and new.document_number == "INV-29"
    assert new.policy_version == LABEL_PAIR_VERSION
    resolver = EvidenceResolver(*records)
    identity = next(a for a in new.anchors if a.kind == "identity")
    text = " ".join(resolver.resolve(ref).raw_text for ref in identity.evidence)
    assert text == "Invoice Document no. INV-29"
    assert all(
        ref.region_id in {r.region_id for r in records[3][0].regions} for ref in identity.evidence
    )
    assert check_document_boundary(*records) == old


@pytest.mark.parametrize(
    "lines",
    [
        split_page(extra=[("OTHER-2", 400.0, 65.0)]),
        split_page(extra=[("intervening", 150.0, 65.0)]),
        [("Invoice", 40.0, 40.0), ("Document no.", 40.0, 65.0), ("INV-29", 240.0, 90.0)],
        [("Invoice", 40.0, 40.0), ("Document no.", 200.0, 65.0), ("INV-29", 400.0, 65.0)],
        split_page(heading="Statement"),
        split_page(value="INV 29"),
        split_page(value="?"),
        split_page(extra=[("overlap", 245.0, 65.0)]),
    ],
)
def test_ambiguous_or_unsupported_association_stays_failed(lines):
    result = check_document_boundary(*snapshot(lines), policy=LABEL_PAIR_VERSION)
    assert not result.accepted and result.policy_version == LABEL_PAIR_VERSION


def test_cross_page_value_never_repairs_an_empty_label():
    records = snapshot(
        ["Invoice", "Document no.", "Page 1 of 2"], ["Invoice INV-29", "Page 2 of 2"]
    )
    assert not check_document_boundary(*records, policy=LABEL_PAIR_VERSION).accepted


def test_repeated_identity_is_one_document_but_second_identity_remains_bundle():
    same = snapshot(
        split_page(extra=[("Page 1 of 2", 40.0, 110.0)]),
        split_page(extra=[("Page 2 of 2", 40.0, 110.0)]),
    )
    assert check_document_boundary(*same, policy=LABEL_PAIR_VERSION).accepted
    different = snapshot(split_page("INV-29"), split_page("INV-30"))
    result = check_document_boundary(*different, policy=LABEL_PAIR_VERSION)
    assert result.failure.code == "multiple_documents"


def test_invalid_geometry_and_unknown_policy_are_not_repaired():
    records = snapshot(split_page())
    page = records[3][0]
    broken = page.model_copy(update={"geometry": None})
    with pytest.raises(BoundaryError):
        check_document_boundary(*records[:3], (broken,), policy=LABEL_PAIR_VERSION)
    with pytest.raises(BoundaryError, match="invalid_boundary_policy"):
        check_document_boundary(*records, policy="unrecognized")


def vertical_page(value="INV-29", *, heading="Invoice", extra=(), value_x=40.0, value_y=125.0):
    return [
        (heading, 400.0, 40.0),
        ("ACME Ltd", 40.0, 40.0),
        ("Document no.", 40.0, 100.0),
        (value, value_x, value_y),
        *extra,
    ]


@pytest.mark.parametrize("method,words", [("native", True), ("paddleocr", False)])
def test_vertical_v3_requires_explicit_selection_and_preserves_heading_label_value(method, words):
    records = snapshot(vertical_page(), method=method, words=words)
    for policy in (BOUNDARY_VERSION, LABEL_PAIR_VERSION):
        assert not check_document_boundary(*records, policy=policy).accepted
    result = check_document_boundary(*records, policy=VERTICAL_PAIR_VERSION)
    assert result.accepted and result.policy_version == VERTICAL_PAIR_VERSION
    assert result.document_number == "INV-29" and result.document_type == "invoice"
    resolver = EvidenceResolver(*records)
    identity = next(a for a in result.anchors if a.kind == "identity")
    assert (
        " ".join(resolver.resolve(r).raw_text for r in identity.evidence)
        == "Invoice Document no. INV-29"
    )


@pytest.mark.parametrize(
    "lines",
    [
        vertical_page(heading="Statement"),
        vertical_page(extra=[("Invoice", 400.0, 200.0)]),
        vertical_page(extra=[("Quotation", 400.0, 200.0)]),
        vertical_page(extra=[("INV-30", 250.0, 125.0)]),
        vertical_page(extra=[("INV-30", 40.0, 135.0)]),
        vertical_page(extra=[("intervening text", 40.0, 115.0)]),
        vertical_page(extra=[("Other label", 250.0, 100.0)]),
        vertical_page(value_x=150.0),
        vertical_page(value_y=200.0),
        vertical_page(value="INV 29"),
        vertical_page(value="?"),
    ],
)
def test_vertical_ambiguity_and_unsupported_association_remain_failed(lines):
    result = check_document_boundary(*snapshot(lines), policy=VERTICAL_PAIR_VERSION)
    assert not result.accepted and result.policy_version == VERTICAL_PAIR_VERSION


def test_vertical_v3_keeps_distinct_identity_and_type_bundle_failures():
    for extra in [("Invoice # OTHER-30", 40.0, 240.0), ("Quotation # OTHER-30", 40.0, 240.0)]:
        result = check_document_boundary(
            *snapshot(vertical_page(extra=[extra])), policy=VERTICAL_PAIR_VERSION
        )
        assert result.failure.code == "multiple_documents"


def test_vertical_v3_keeps_multipage_identity_and_page_coverage_checks():
    same = snapshot(
        vertical_page(extra=[("Page 1 of 2", 40.0, 240.0)]),
        vertical_page(extra=[("Page 2 of 2", 40.0, 240.0)]),
    )
    assert check_document_boundary(*same, policy=VERTICAL_PAIR_VERSION).accepted
    different = snapshot(vertical_page(), vertical_page("INV-30"))
    assert (
        check_document_boundary(*different, policy=VERTICAL_PAIR_VERSION).failure.code
        == "multiple_documents"
    )
    missing = snapshot([("Invoice", 400.0, 40.0), ("Document no.", 40.0, 100.0)], ["INV-29"])
    assert not check_document_boundary(*missing, policy=VERTICAL_PAIR_VERSION).accepted


def test_vertical_v3_retains_supported_v2_pairing():
    records = snapshot(split_page())
    result = check_document_boundary(*records, policy=VERTICAL_PAIR_VERSION)
    assert result.accepted and result.document_number == "INV-29"
