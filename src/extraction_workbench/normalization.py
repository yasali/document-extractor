"""Explicit source-preserving normalization, not arithmetic or semantic validation.

Callers supply trusted T008 resolver outputs, never provider-normalized facts. Missingness needs
an explicit caller coverage verdict. Bare currency symbols and unsupported syntax stay unresolved.
Numeric parsing uses Decimal strings and performs no arithmetic, quantization or float conversion.
"""

import re
from dataclasses import dataclass
from dataclasses import field as dataclass_field
from datetime import date
from decimal import Decimal
from typing import Final, Literal

from extraction_workbench.config import Conventions, ResourceLimits, canonical_sha256
from extraction_workbench.contracts import (
    CurrencyField,
    DescriptionField,
    DocumentDateField,
    DocumentNumberField,
    FieldProposal,
    Finding,
    MoneyField,
    QuantityField,
    Sha256,
    StrictRecord,
    VendorField,
)
from extraction_workbench.evidence import ResolvedEvidence

NORMALIZER_VERSION: Final = "extract-normalizer-v1"
Role = Literal[
    "vendor_name",
    "document_number",
    "description",
    "document_date",
    "currency",
    "quantity",
    "unit_price",
    "printed_line_total",
    "printed_subtotal",
    "printed_tax",
    "printed_total",
]
_MONEY = frozenset(
    {"unit_price", "printed_line_total", "printed_subtotal", "printed_tax", "printed_total"}
)
_FIELDS: dict[str, type[FieldProposal]] = {
    "vendor_name": VendorField,
    "document_number": DocumentNumberField,
    "description": DescriptionField,
    "document_date": DocumentDateField,
    "currency": CurrencyField,
    "quantity": QuantityField,
    **{role: MoneyField for role in _MONEY},
}
_MESSAGES = {
    "source_unreadable": "Observed source is unreadable or only partly recognized.",
    "ambiguous_number": "More than one numeric interpretation fits the declared conventions.",
    "unsupported_number": "Observed number syntax is unsupported; no value was guessed.",
    "unsupported_precision": "Printed monetary precision exceeds the supported currency scale.",
    "ambiguous_date": "More than one calendar date fits the declared conventions.",
    "unsupported_date": "Observed date is invalid or outside the supported grammar.",
    "ambiguous_currency": "Source does not identify one supported currency code unambiguously.",
    "unsupported_currency": "Observed currency code is outside the selected policy.",
    "currency_unresolved": "Money requires a resolved supported source currency under this policy.",
    "conflicting_occurrences": "Distinct source occurrences have conflicting normalized values.",
}


class NormalizationError(ValueError):
    """Fixed safe diagnostics without document text, values or provider errors."""

    def __init__(
        self,
        code: str,
        *,
        limit_name: str | None = None,
        configured_limit: int | None = None,
        observed_value: int | None = None,
    ) -> None:
        super().__init__(code)
        self.limit_name = limit_name
        self.configured_limit = configured_limit
        self.observed_value = observed_value


class NormalizationResult(StrictRecord):
    role: Role
    field: FieldProposal
    findings: tuple[Finding, ...]
    sources: tuple[ResolvedEvidence, ...]
    currency: CurrencyField | None
    conventions_sha256: Sha256
    limits_sha256: Sha256
    normalizer_version: Literal["extract-normalizer-v1"]


def _number(text: str, convention: str) -> tuple[Decimal | None, str | None]:
    """Validate both interpretations before money-scale checks; precision cannot choose locale."""
    separators = {"decimal_point": (".",), "decimal_comma": (",",), "unambiguous_only": (".", ",")}[
        convention
    ]
    candidates: dict[str, Decimal] = {}
    for decimal_separator in separators:
        other = "," if decimal_separator == "." else "."
        for grouping in (other, " ", "\u00a0", "\u202f"):
            integer = rf"(?:[0-9]+|[1-9][0-9]{{0,2}}(?:{re.escape(grouping)}[0-9]{{3}})+)"
            grammar = rf"[+-]?{integer}(?:{re.escape(decimal_separator)}[0-9]+)?"
            if re.fullmatch(grammar, text):
                value = Decimal(text.replace(grouping, "").replace(decimal_separator, "."))
                candidates[format(value, "f")] = value
    if not candidates:
        return None, "unsupported_number"
    if len(candidates) != 1:
        return None, "ambiguous_number"
    return next(iter(candidates.values())), None


def _date(text: str, convention: str) -> tuple[str | None, str | None]:
    candidates = set()
    iso = re.fullmatch(r"([0-9]{4})-([0-9]{2})-([0-9]{2})", text)
    if iso:
        try:
            return date(*(int(part) for part in iso.groups())).isoformat(), None
        except ValueError:
            return None, "unsupported_date"
    modes = ("ymd", "dmy", "mdy") if convention == "unambiguous_only" else (convention,)
    for mode in modes:
        pattern = (
            r"([0-9]{4})([-/.])([0-9]{1,2})\2([0-9]{1,2})"
            if mode == "ymd"
            else r"([0-9]{1,2})([-/.])([0-9]{1,2})\2([0-9]{4})"
        )
        match = re.fullmatch(pattern, text)
        if match is None:
            continue
        first, _, second, third = match.groups()
        a, b, c = int(first), int(second), int(third)
        year, month, day = (a, b, c) if mode == "ymd" else (c, b, a) if mode == "dmy" else (c, a, b)
        try:
            candidates.add(date(year, month, day).isoformat())
        except ValueError:
            pass
    if not candidates:
        return None, "unsupported_date"
    if len(candidates) != 1:
        return None, "ambiguous_date"
    return next(iter(candidates)), None


@dataclass(frozen=True)
class Normalizer:
    conventions: Conventions
    limits: ResourceLimits
    _conventions_hash: str = dataclass_field(init=False, repr=False)
    _limits_hash: str = dataclass_field(init=False, repr=False)

    def __post_init__(self) -> None:
        try:
            object.__setattr__(self, "conventions", Conventions.model_validate(self.conventions))
            object.__setattr__(self, "limits", ResourceLimits.model_validate(self.limits))
        except (ValueError, TypeError):
            raise NormalizationError("invalid_normalization_input") from None
        object.__setattr__(self, "_conventions_hash", canonical_sha256(self.conventions))
        object.__setattr__(self, "_limits_hash", canonical_sha256(self.limits))

    def _rule(self, role: Role) -> str:
        return f"{NORMALIZER_VERSION}/{role}/{self._conventions_hash}/{self._limits_hash}"

    def _parse(self, role: Role, raw_text: str) -> tuple[str | None, str | None]:
        text = raw_text.strip()
        if role in {"vendor_name", "description"}:
            return " ".join(text.split()), None
        if role == "document_number":
            return text, None
        if role == "document_date":
            return _date(text, self.conventions.date_convention)
        if role == "currency":
            if not re.fullmatch(r"[a-zA-Z]{3}", text):
                return None, "ambiguous_currency"
            code = text.upper()
            if code not in {item.code for item in self.conventions.currencies}:
                return None, "unsupported_currency"
            return code, None
        value, error = _number(text, self.conventions.number_convention)
        if value is None:
            return None, error
        if role in _MONEY:
            # Fixed-point formatting only pads after checking precision; it never discards digits.
            fixed = format(value, "f")
            if "." in fixed and len(fixed.split(".")[1]) > 2:
                return None, "unsupported_precision"
            return format(value, ".2f"), None
        return format(value, "f"), None

    def _currency(
        self,
        result: NormalizationResult | None,
        sources: tuple[ResolvedEvidence, ...],
    ) -> CurrencyField | None:
        if result is None:
            return None
        result = NormalizationResult.model_validate(result)
        if (
            result.role != "currency"
            or result.conventions_sha256 != self._conventions_hash
            or result.limits_sha256 != self._limits_hash
        ):
            raise NormalizationError("invalid_normalization_input")
        field = CurrencyField.model_validate(result.field.model_dump())
        if not result.sources:
            if field.status == "missing":
                return None
            raise NormalizationError("invalid_normalization_input")
        scope = (sources[0].reference.document_sha256, sources[0].reference.attempt_id)
        if any(
            (source.reference.document_sha256, source.reference.attempt_id) != scope
            for source in result.sources
        ):
            raise NormalizationError("invalid_normalization_input")
        if field.status != "extracted" or field.value not in {
            c.code for c in self.conventions.currencies
        }:
            return None
        # A supplied normalized value is not source proof. Reproduce extracted currency
        # from the trusted resolver snippets before allowing it to support money. Explicit
        # unresolved statuses above remain unresolved even when their text could parse.
        expected = self.normalize("currency", result.sources)
        if (
            result.normalizer_version != NORMALIZER_VERSION
            or field.model_dump() != expected.field.model_dump()
            or result.findings != expected.findings
        ):
            raise NormalizationError("invalid_normalization_input")
        return field

    def normalize(
        self,
        role: Role,
        sources: tuple[ResolvedEvidence, ...],
        *,
        coverage_complete: bool = False,
        unreadable: bool = False,
        currency: NormalizationResult | None = None,
    ) -> NormalizationResult:
        """Normalize caller-selected occurrences. The caller owns role meaning and coverage.

        Multiple snippets are retained individually; field.raw_text uses newline occurrence
        separators, explicitly covered by the versioned rule, never a claimed contiguous span.
        """
        try:
            if (
                role not in _FIELDS
                or not isinstance(sources, tuple)
                or type(coverage_complete) is not bool
                or type(unreadable) is not bool
                or (role not in _MONEY and currency is not None)
            ):
                raise NormalizationError("invalid_normalization_input")
            checked = tuple(ResolvedEvidence.model_validate(source) for source in sources)
            references = tuple(source.reference for source in checked)
            if len(set(references)) != len(references):
                raise NormalizationError("invalid_normalization_input")
            if len({(ref.document_sha256, ref.attempt_id) for ref in references}) > 1:
                raise NormalizationError("invalid_normalization_input")
            snippets = tuple(source.raw_text for source in checked if source.raw_text is not None)
            size = sum(len(snippet) for snippet in snippets) + max(0, len(snippets) - 1)
            if size > self.limits.max_raw_text_characters:
                raise NormalizationError(
                    "original_text_limit_exceeded",
                    limit_name="max_raw_text_characters",
                    configured_limit=self.limits.max_raw_text_characters,
                    observed_value=size,
                )
            raw = "\n".join(snippets) if snippets else None
            code_set: set[str] = set()
            value = None
            currency_field = None
            if not checked:
                if not coverage_complete or unreadable:
                    raise NormalizationError("incomplete_source_coverage")
                status: Literal["missing", "unreadable", "ambiguous", "extracted"] = "missing"
            elif unreadable or any(
                source.raw_text is None or not source.raw_text.strip() for source in checked
            ):
                status = "unreadable"
                code_set.add("source_unreadable")
            else:
                if role in _MONEY:
                    currency_field = self._currency(currency, checked)
                if role in _MONEY and currency_field is None:
                    status = "ambiguous"
                    code_set.add("currency_unresolved")
                else:
                    values = set()
                    for source in checked:
                        # Above branch establishes that every selected occurrence has source text.
                        if source.raw_text is None:
                            raise NormalizationError("invalid_normalization_input")
                        parsed, error = self._parse(role, source.raw_text)
                        if error is not None:
                            code_set.add(error)
                        elif parsed is not None:
                            values.add(parsed)
                    if code_set:
                        status = "ambiguous"
                    elif len(values) != 1:
                        status = "ambiguous"
                        code_set.add("conflicting_occurrences")
                    else:
                        status = "extracted"
                        value = next(iter(values))
            domain_cap = {
                "vendor_name": self.limits.max_vendor_characters,
                "document_number": self.limits.max_document_number_characters,
                "description": self.limits.max_description_characters,
            }.get(role)
            if (
                status == "extracted"
                and domain_cap is not None
                and (size > domain_cap or len(value or "") > domain_cap)
            ):
                raise NormalizationError(
                    "original_text_limit_exceeded",
                    limit_name={
                        "vendor_name": "max_vendor_characters",
                        "document_number": "max_document_number_characters",
                        "description": "max_description_characters",
                    }[role],
                    configured_limit=domain_cap,
                    observed_value=max(size, len(value or "")),
                )
            field = _FIELDS[role](
                value=value,
                status=status,
                raw_text=raw,
                evidence=references,
                normalization_rule=None if status == "missing" else self._rule(role),
            )
            findings = tuple(
                Finding(
                    code=code,
                    severity="warning",
                    field_paths=(role,),
                    page_numbers=tuple(sorted({ref.page_number for ref in references})),
                    evidence=references,
                    explanation=_MESSAGES[code],
                )
                for code in sorted(code_set)
            )
            return NormalizationResult(
                role=role,
                field=field,
                findings=findings,
                sources=checked,
                currency=currency_field,
                conventions_sha256=self._conventions_hash,
                limits_sha256=self._limits_hash,
                normalizer_version=NORMALIZER_VERSION,
            )
        except NormalizationError:
            raise
        except (ValueError, TypeError, ArithmeticError, KeyError):
            raise NormalizationError("invalid_normalization_input") from None
