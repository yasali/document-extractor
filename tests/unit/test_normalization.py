"""Normalization examples over synthetic trusted resolver output; no extraction-quality claim."""

from dataclasses import FrozenInstanceError
from decimal import localcontext
from pathlib import Path
from uuid import uuid4

import pytest

from extraction_workbench.config import load_profile
from extraction_workbench.contracts import (
    CanonicalBox,
    EvidenceReference,
    PageGeometry,
    Point,
    RawSpan,
)
from extraction_workbench.evidence import ResolvedEvidence
from extraction_workbench.normalization import NormalizationError, Normalizer

ROOT = Path(__file__).resolve().parents[2]
ATTEMPT = uuid4()


def source(text):
    return ResolvedEvidence(
        reference=EvidenceReference(
            document_sha256="a" * 64,
            attempt_id=ATTEMPT,
            observation_id=uuid4(),
            page_number=1,
            region_id=uuid4(),
            token_ids=(),
            raw_span=RawSpan(start=0, end=len(text)) if text else None,
            method="native",
            unit_id=None,
            call_id=None,
        ),
        raw_text=text,
        canonical_bbox=CanonicalBox(x0=0.0, y0=0.0, x1=0.5, y1=0.5),
        raw_polygon=(Point(x=0.0, y=0.0), Point(x=50.0, y=0.0), Point(x=50.0, y=50.0)),
        geometry=PageGeometry.model_validate_json("""{
            "source_width":100,"source_height":100,"source_frame":"pdf_top_left_points",
            "crop_box":null,"rotation":0,"bitmap_width":100,"bitmap_height":100,"render_dpi":72,
            "source_to_canonical":{"a":0.01,"b":0,"c":0,"d":0.01,"e":0,"f":0},
            "preprocessing_transforms":[],"orientation_normalized":false}"""),
    )


def normalizer(*, number="unambiguous_only", date="unambiguous_only"):
    profile = load_profile(ROOT / "configs/extract-rules.toml")
    conventions = profile.conventions.model_copy(
        update={"number_convention": number, "date_convention": date}
    )
    return Normalizer(conventions, profile.limits)


def money(text, *, number="unambiguous_only", currency="USD"):
    host = normalizer(number=number)
    context = host.normalize("currency", (source(currency),))
    return host.normalize("printed_tax", (source(text),), currency=context)


def test_missing_tax_and_printed_zero_are_distinct():
    host = normalizer()
    missing = host.normalize("printed_tax", (), coverage_complete=True)
    zero = money("0.00")
    assert missing.field.status == "missing" and missing.field.value is None
    assert missing.field.raw_text is None and missing.field.evidence == ()
    assert zero.field.status == "extracted" and zero.field.value == "0.00"
    assert zero.field.raw_text == "0.00" and zero.field.evidence
    with pytest.raises(NormalizationError, match="incomplete_source_coverage"):
        host.normalize("printed_tax", ())


@pytest.mark.parametrize(
    "text,mode,expected",
    [
        ("-12.50", "unambiguous_only", "-12.50"),
        ("0", "unambiguous_only", "0.00"),
        ("+0012.5", "unambiguous_only", "12.50"),
        ("1,234.50", "unambiguous_only", "1234.50"),
        ("1.234,50", "unambiguous_only", "1234.50"),
        ("1,234", "decimal_point", "1234.00"),
        ("1,23", "decimal_comma", "1.23"),
        ("1 234,50", "decimal_comma", "1234.50"),
        ("1\u00a0234.50", "decimal_point", "1234.50"),
        ("1\u202f234,50", "decimal_comma", "1234.50"),
        ("-0.00", "unambiguous_only", "-0.00"),
    ],
)
def test_supported_money_formats_preserve_exact_meaning(text, mode, expected):
    result = money(text, number=mode)
    assert result.field.status == "extracted"
    assert result.field.value == expected
    assert result.field.raw_text == text
    assert result.sources[0].raw_text == text
    assert result.field.normalization_rule.startswith("extract-normalizer-v1/")
    assert not result.findings


@pytest.mark.parametrize(
    "text,mode,code",
    [
        ("1,234", "unambiguous_only", "ambiguous_number"),
        ("1.234", "unambiguous_only", "ambiguous_number"),
        ("12.340", "decimal_point", "unsupported_precision"),
        ("12,3456", "decimal_comma", "unsupported_precision"),
        ("1,23", "decimal_point", "unsupported_number"),
        ("1,23,456.00", "decimal_point", "unsupported_number"),
        ("NaN", "decimal_point", "unsupported_number"),
        ("Infinity", "decimal_point", "unsupported_number"),
        ("1e3", "decimal_point", "unsupported_number"),
        ("1_000.00", "decimal_point", "unsupported_number"),
        ("USD 12.00", "decimal_point", "unsupported_number"),
    ],
)
def test_ambiguous_or_unsupported_numbers_stay_unresolved(text, mode, code):
    result = money(text, number=mode)
    assert result.field.value is None and result.field.status == "ambiguous"
    assert result.field.raw_text == text
    assert code in {finding.code for finding in result.findings}


@pytest.mark.parametrize("text", [1.5, True, float("nan"), 12, ["1.00"]])
def test_non_string_source_values_are_rejected_without_coercion(text):
    forged = source("1.00").model_copy(update={"raw_text": text})
    with pytest.raises(NormalizationError, match="invalid_normalization_input"):
        normalizer().normalize("quantity", (forged,))


def test_decimal_context_does_not_round_large_printed_amounts():
    with localcontext() as context:
        context.prec = 2
        assert money("12345678901234567890.12").field.value == "12345678901234567890.12"


@pytest.mark.parametrize(
    "text,mode,expected",
    [
        ("-001.2500", "decimal_point", "-1.2500"),
        ("12,3456", "decimal_comma", "12.3456"),
        ("1234", "unambiguous_only", "1234"),
    ],
)
def test_quantity_retains_observed_fractional_precision(text, mode, expected):
    result = normalizer(number=mode).normalize("quantity", (source(text),))
    assert result.field.value == expected and result.field.raw_text == text


@pytest.mark.parametrize(
    "text,mode,expected",
    [
        ("2026-10-19", "unambiguous_only", "2026-10-19"),
        ("31/01/2026", "unambiguous_only", "2026-01-31"),
        ("01/31/2026", "unambiguous_only", "2026-01-31"),
        ("02/02/2026", "unambiguous_only", "2026-02-02"),
        ("01/02/2026", "dmy", "2026-02-01"),
        ("01/02/2026", "mdy", "2026-01-02"),
        ("2026/10/19", "ymd", "2026-10-19"),
        ("29.02.2024", "dmy", "2024-02-29"),
    ],
)
def test_valid_dates_obey_explicit_or_unambiguous_conventions(text, mode, expected):
    result = normalizer(date=mode).normalize("document_date", (source(text),))
    assert result.field.value == expected
    assert result.field.raw_text == text


@pytest.mark.parametrize(
    "text,mode,code",
    [
        ("01/02/2026", "unambiguous_only", "ambiguous_date"),
        ("29/02/2026", "dmy", "unsupported_date"),
        ("01/31/2026", "dmy", "unsupported_date"),
        ("2026-13-01", "unambiguous_only", "unsupported_date"),
        ("01/02/26", "unambiguous_only", "unsupported_date"),
        ("today", "unambiguous_only", "unsupported_date"),
    ],
)
def test_ambiguous_invalid_and_unsupported_dates_remain_unresolved(text, mode, code):
    result = normalizer(date=mode).normalize("document_date", (source(text),))
    assert result.field.value is None and result.field.status == "ambiguous"
    assert result.findings[0].code == code


@pytest.mark.parametrize("code", ["USD", "EUR", "GBP", "SEK", "usd"])
def test_explicit_supported_currency_codes(code):
    assert normalizer().normalize("currency", (source(code),)).field.value == code.upper()


@pytest.mark.parametrize(
    "text,code",
    [
        ("$", "ambiguous_currency"),
        ("kr", "ambiguous_currency"),
        ("€", "ambiguous_currency"),
        ("JPY", "unsupported_currency"),
        ("USD/EUR", "ambiguous_currency"),
    ],
)
def test_currency_is_never_guessed_from_symbols_or_profile_membership(text, code):
    result = normalizer().normalize("currency", (source(text),))
    assert result.field.value is None and result.findings[0].code == code


def test_money_requires_currency_evidence_for_the_same_policy_and_source():
    host = normalizer()
    result = host.normalize("printed_total", (source("12.00"),))
    assert result.field.value is None and result.findings[0].code == "currency_unresolved"
    currency = host.normalize("currency", (source("USD"),))
    foreign = source("12.00")
    foreign = foreign.model_copy(
        update={"reference": foreign.reference.model_copy(update={"attempt_id": uuid4()})}
    )
    with pytest.raises(NormalizationError, match="invalid_normalization_input"):
        host.normalize("printed_total", (foreign,), currency=currency)
    with pytest.raises(NormalizationError):
        normalizer(number="decimal_comma").normalize(
            "printed_total", (source("12,00"),), currency=currency
        )


def test_unsupported_currency_does_not_promote_a_money_value():
    result = money("12.00", currency="JPY")
    assert result.field.value is None and result.findings[0].code == "currency_unresolved"


def test_explicitly_missing_currency_keeps_money_unresolved():
    host = normalizer()
    currency = host.normalize("currency", (), coverage_complete=True)
    result = host.normalize("printed_total", (source("12.00"),), currency=currency)
    assert result.field.value is None and result.field.status == "ambiguous"
    assert result.findings[0].code == "currency_unresolved"


def test_normalizer_snapshot_cannot_change_policy_behind_its_rule_identity():
    host = normalizer()
    with pytest.raises(FrozenInstanceError):
        host.conventions = normalizer(number="decimal_comma").conventions


def test_repeated_values_keep_all_evidence_and_conflicts_remain_ambiguous():
    host = normalizer()
    first, same, other = source("ACME"), source(" ACME "), source("OTHER")
    consistent = host.normalize("vendor_name", (first, same))
    assert consistent.field.value == "ACME" and len(consistent.field.evidence) == 2
    assert consistent.sources == (first, same)
    assert consistent.field.raw_text == "ACME\n ACME "
    conflict = host.normalize("vendor_name", (first, other))
    assert conflict.field.value is None and conflict.field.status == "ambiguous"
    assert conflict.findings[0].code == "conflicting_occurrences"


def test_conflicting_currencies_dates_and_money_remain_distinct_occurrences():
    host = normalizer()
    for role, texts in (
        ("currency", ("USD", "EUR")),
        ("document_date", ("2026-01-01", "2026-01-02")),
    ):
        result = host.normalize(role, tuple(source(text) for text in texts))
        assert result.field.status == "ambiguous" and result.field.value is None
        assert result.findings[0].code == "conflicting_occurrences"
    currency = host.normalize("currency", (source("USD"),))
    result = host.normalize("printed_tax", (source("0.00"), source("1.00")), currency=currency)
    assert result.field.status == "ambiguous" and result.field.value is None


def test_text_rules_preserve_names_punctuation_and_original_snippets():
    host = normalizer()
    result = host.normalize("vendor_name", (source("  A&B,\n  Ltd.  "),))
    assert result.field.value == "A&B, Ltd."
    assert result.field.raw_text == "  A&B,\n  Ltd.  "
    assert host.normalize("document_number", (source(" INV  001/A "),)).field.value == "INV  001/A"
    assert (
        host.normalize("description", (source("First\nline — part A"),)).field.value
        == "First line — part A"
    )


@pytest.mark.parametrize(
    "sources,flag", [((None,), False), (("12?45",), True), (("",), False), (("0.00", None), False)]
)
def test_unreadable_is_never_missing_or_zero(sources, flag):
    result = normalizer().normalize(
        "printed_tax", tuple(source(text) for text in sources), unreadable=flag
    )
    assert result.field.status == "unreadable" and result.field.value is None
    assert result.field.evidence and result.findings[0].code == "source_unreadable"


def test_limit_boundaries_never_truncate_original_text():
    host = normalizer()
    value = "A" * host.limits.max_vendor_characters
    assert host.normalize("vendor_name", (source(value),)).field.value == value
    with pytest.raises(NormalizationError, match="original_text_limit_exceeded") as caught:
        host.normalize("vendor_name", (source(value + " "),))
    assert (
        caught.value.limit_name,
        caught.value.configured_limit,
        caught.value.observed_value,
    ) == (
        "max_vendor_characters",
        512,
        513,
    )
    with pytest.raises(NormalizationError, match="original_text_limit_exceeded"):
        host.normalize("description", (source("A" * (host.limits.max_raw_text_characters + 1)),))


def test_rules_bind_policy_and_findings_hide_private_input():
    host = normalizer()
    first = host.normalize("quantity", (source("1.00"),))
    second = normalizer(number="decimal_point").normalize("quantity", (source("1.00"),))
    assert first.field.normalization_rule != second.field.normalization_rule
    bad = host.normalize("document_date", (source("SECRET_DOCUMENT"),))
    assert all("SECRET" not in finding.explanation for finding in bad.findings)
    with pytest.raises(NormalizationError, match="invalid_normalization_input"):
        host.normalize("SECRET_ROLE", (source("secret"),))


def test_mixed_sources_duplicate_refs_and_unsafe_options_fail():
    host = normalizer()
    first = source("ACME")
    foreign = first.model_copy(
        update={"reference": first.reference.model_copy(update={"document_sha256": "b" * 64})}
    )
    for sources in ((first, foreign), (first, first)):
        with pytest.raises(NormalizationError, match="invalid_normalization_input"):
            host.normalize("vendor_name", sources)
    with pytest.raises(NormalizationError):
        host.normalize("vendor_name", (), coverage_complete=1)
