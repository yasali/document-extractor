"""Fixed source spans and real resolver checks; no model, labels or quality claim."""

from decimal import localcontext

import pytest
from test_normalization import normalizer
from test_rules_mapping import snapshot

from extraction_workbench.contracts import EvidenceReference, RawSpan
from extraction_workbench.evidence import EvidenceResolver
from extraction_workbench.normalization import NormalizationError


def resolved(*texts):
    """Return trusted source-local spans, including tokenless unreadable regions."""
    prefix = "printed["
    lines = [("Anchor", 40.0, 20.0)] + [
        (prefix + (value if value is not None else "?") + "]", 40.0, float(50 + i * 25))
        for i, value in enumerate(texts)
    ]
    source, document, attempt, pages = snapshot(lines, whole_regions=True)
    page = pages[0]
    region_values = list(page.regions)
    removed = set()
    for index, value in enumerate(texts, 1):
        if value is None:
            removed.add(region_values[index].region_id)
            region_values[index] = region_values[index].model_copy(update={"text": None})
    page = page.model_copy(
        update={
            "regions": tuple(region_values),
            "tokens": tuple(t for t in page.tokens if t.region_id not in removed),
        }
    )
    resolver = EvidenceResolver(source, document, attempt, (page,))
    references = tuple(
        EvidenceReference(
            document_sha256=source.content_sha256,
            attempt_id=attempt.attempt_id,
            observation_id=page.observation_id,
            page_number=1,
            region_id=region.region_id,
            token_ids=(),
            raw_span=RawSpan(start=len(prefix), end=len(prefix) + len(value)) if value else None,
            method="native",
            unit_id=None,
            call_id=None,
        )
        for value, region in zip(texts, page.regions[1:], strict=True)
    )
    return tuple(resolver.resolve(ref) for ref in references)


def amount(*texts, currency="USD", number="unambiguous_only"):
    host = normalizer(number=number)
    cur, *sources = resolved(currency, *texts)
    context = host.normalize("currency", (cur,))
    return host.normalize("printed_tax", tuple(sources), currency=context), context


def test_tokenless_unreadable_region_is_evidence_without_an_invented_value():
    evidence = resolved(None)[0]
    result = normalizer().normalize("printed_tax", (evidence,))
    assert result.field.status == "unreadable" and result.field.value is None
    assert result.field.raw_text is None
    assert result.field.evidence == (evidence.reference,)
    assert not evidence.reference.token_ids and evidence.reference.raw_span is None
    assert result.sources[0].canonical_bbox == evidence.canonical_bbox
    assert result.findings[0].code == "source_unreadable"


@pytest.mark.parametrize("text", ["0.00", "12?45", "   "])
def test_partial_or_explicitly_unreadable_amount_never_becomes_missing_or_zero(text):
    evidence = resolved(text)[0]
    result = normalizer().normalize("printed_tax", (evidence,), unreadable=True)
    assert result.field.status == "unreadable" and result.field.value is None
    assert result.field.raw_text == text
    assert result.field.evidence == (evidence.reference,)


def test_readable_zero_and_unreadable_occurrence_retain_both_sources():
    evidence = resolved("0.00", None)
    result = normalizer().normalize("printed_tax", evidence)
    assert result.field.status == "unreadable" and result.field.value is None
    assert result.sources == evidence
    assert result.field.evidence == tuple(s.reference for s in evidence)
    assert result.field.raw_text == "0.00"


def test_missing_zero_and_unreadable_are_three_separate_outcomes():
    host = normalizer()
    missing = host.normalize("printed_tax", (), coverage_complete=True)
    zero, _ = amount("0.00")
    unreadable = host.normalize("printed_tax", resolved(None))
    assert [r.field.status for r in (missing, zero, unreadable)] == [
        "missing",
        "extracted",
        "unreadable",
    ]
    assert [r.field.value for r in (missing, zero, unreadable)] == [None, "0.00", None]
    assert not missing.field.evidence and zero.field.evidence and unreadable.field.evidence
    with pytest.raises(NormalizationError, match="incomplete_source_coverage"):
        host.normalize("printed_tax", ())


@pytest.mark.parametrize("texts", [("0.00", "1.00"), ("1.00", "-1.00"), ("12.00", "13.00")])
def test_conflicting_printed_amounts_keep_both_sources_and_rule_identity(texts):
    result, _ = amount(*texts)
    assert result.field.status == "ambiguous" and result.field.value is None
    assert result.field.raw_text == "\n".join(texts)
    assert len(result.field.evidence) == 2 and len(set(result.field.evidence)) == 2
    assert "conflicting_occurrences" in {f.code for f in result.findings}
    assert result.field.normalization_rule.startswith("extract-normalizer-v1/printed_tax/")


def test_equal_supported_occurrences_preserve_both_even_after_normalization():
    result, _ = amount("0", "0.00")
    assert result.field.value == "0.00"
    assert result.field.raw_text == "0\n0.00"
    assert len(result.field.evidence) == 2


@pytest.mark.parametrize("text", ["1,234", "1.234", "9,876", "9.876"])
def test_precision_cannot_choose_between_grouping_and_decimal_interpretations(text):
    result, _ = amount(text)
    assert result.field.status == "ambiguous" and result.field.value is None
    assert result.field.raw_text == text
    assert "ambiguous_number" in {f.code for f in result.findings}


@pytest.mark.parametrize("text", ["12.340", "0.000", "-1.2345", "999.999"])
def test_unsupported_precision_is_not_rounded_or_trimmed(text):
    with localcontext() as ctx:
        ctx.prec = 2
        result, _ = amount(text, number="decimal_point")
    assert result.field.value is None and result.field.raw_text == text
    assert "unsupported_precision" in {f.code for f in result.findings}


@pytest.mark.parametrize("text", ["$", "€", "kr", "JPY", "USD/EUR"])
def test_unresolved_currency_or_scale_cannot_fill_a_monetary_value(text):
    result, context = amount("12.00", currency=text)
    assert context.field.status == "ambiguous" and context.field.value is None
    assert context.field.evidence and context.field.raw_text == text
    assert result.field.status == "ambiguous" and result.field.value is None
    assert result.field.raw_text == "12.00" and result.field.evidence
    assert "currency_unresolved" in {f.code for f in result.findings}


@pytest.mark.parametrize(
    "text,code",
    [
        ("01/02/2026", "ambiguous_date"),
        ("02.03.2026", "ambiguous_date"),
        ("29/02/2026", "unsupported_date"),
        ("01/02/26", "unsupported_date"),
    ],
)
def test_unresolved_dates_keep_their_printed_source_and_rule(text, code):
    result = normalizer().normalize("document_date", resolved(text))
    assert result.field.status == "ambiguous" and result.field.value is None
    assert result.field.raw_text == text and result.field.evidence
    assert code in {f.code for f in result.findings}
    assert result.field.normalization_rule


@pytest.mark.parametrize(
    "role,text,value",
    [
        ("vendor_name", "A&B, Ltd.", "A&B, Ltd."),
        ("description", "M8 — A/B (rev. 2)", "M8 — A/B (rev. 2)"),
        ("document_number", "INV-001/A.", "INV-001/A."),
    ],
)
def test_punctuation_is_not_silently_deleted(role, text, value):
    result = normalizer().normalize(role, resolved(text))
    assert result.field.value == value and result.field.raw_text == text


@pytest.mark.parametrize("text", ["12.00?", "~12.00", "(12.00)", "12.00 USD", "1e3"])
def test_numeric_annotations_are_not_stripped_into_guessed_amounts(text):
    result, _ = amount(text, number="decimal_point")
    assert result.field.status == "ambiguous" and result.field.value is None
    assert result.field.raw_text == text
    assert "unsupported_number" in {f.code for f in result.findings}


@pytest.mark.parametrize("text", ["$", "JPY", "USD/EUR", "EUR"])
def test_claimed_supported_currency_must_match_trusted_source_normalization(text):
    host = normalizer()
    currency_source, money_source = resolved(text, "12.00")
    original = host.normalize("currency", (currency_source,))
    asserted = original.model_copy(
        update={"field": original.field.model_copy(update={"status": "extracted", "value": "USD"})}
    )
    with pytest.raises(NormalizationError, match="invalid_normalization_input"):
        host.normalize("printed_total", (money_source,), currency=asserted)


@pytest.mark.parametrize("fault", ["evidence", "raw_text", "rule"])
def test_currency_context_cannot_substitute_field_provenance(fault):
    host = normalizer()
    cur, money_source, other = resolved("USD", "12.00", "EUR")
    original = host.normalize("currency", (cur,))
    changes = {
        "evidence": {"evidence": (other.reference,)},
        "raw_text": {"raw_text": "EUR"},
        "rule": {"normalization_rule": "model-says-USD"},
    }[fault]
    asserted = original.model_copy(update={"field": original.field.model_copy(update=changes)})
    with pytest.raises(NormalizationError, match="invalid_normalization_input"):
        host.normalize("printed_total", (money_source,), currency=asserted)


def test_explicit_unresolved_currency_remains_unresolved_even_when_text_parses():
    host = normalizer()
    cur, money_source = resolved("USD", "12.00")
    original = host.normalize("currency", (cur,))
    unresolved = original.model_copy(
        update={"field": original.field.model_copy(update={"status": "ambiguous", "value": None})}
    )
    result = host.normalize("printed_total", (money_source,), currency=unresolved)
    assert result.field.status == "ambiguous" and result.field.value is None
    assert result.findings[0].code == "currency_unresolved"
