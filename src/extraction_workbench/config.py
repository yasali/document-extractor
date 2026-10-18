"""Explicit, frozen Extract policy; loading never acquires or probes a provider.

TOML arrays cross the strict JSON boundary as tuples. All operative fields participate
in the hash, including declared local paths. Relocating an asset changes that identity.
Provider existence, content hashes, versions and compatibility require later real checks.
"""

import hashlib
import ipaddress
import json
import tomllib
from pathlib import Path
from typing import Annotated, Literal, Self
from urllib.parse import urlsplit

from pydantic import Field, StringConstraints, field_validator, model_validator

from extraction_workbench.contracts import (
    MAX_DESCRIPTION_CHARACTERS,
    MAX_DOCUMENT_NUMBER_CHARACTERS,
    MAX_DOCUMENT_ROWS,
    MAX_PAGE_CHARACTERS,
    MAX_PAGE_REGIONS,
    MAX_PAGE_TOKENS,
    MAX_PAGES,
    MAX_RAW_TEXT_CHARACTERS,
    MAX_UPLOAD_BYTES,
    MAX_VENDOR_CHARACTERS,
    CurrencyPolicy,
    CurrencySupport,
    FiniteNumber,
    NonemptyText,
    PositiveNumber,
    Sha256,
    StrictRecord,
)

PositiveInt = Annotated[int, Field(gt=0)]
ProfileId = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9-]{0,63}$")]


class ConfigurationError(ValueError):
    """Safe diagnostic without original TOML, paths, credentials or validation inputs."""


def canonical_sha256(record: StrictRecord) -> str:
    """Hash normalized JSON primitives with sorted object keys; array order is meaningful."""
    payload = json.dumps(
        record.model_dump(mode="json"),
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _count(value: int, *, positive: bool = False) -> None:
    if not isinstance(value, int) or isinstance(value, bool) or value < (1 if positive else 0):
        raise ConfigurationError("counts must be explicit integers within their bounds")


class ResourceLimits(StrictRecord):
    """R7/U1 inclusive limits. Later workers must enforce deadlines and actual counts."""

    version: Literal["extract-limits-v1"]
    max_upload_bytes: Annotated[PositiveInt, Field(le=MAX_UPLOAD_BYTES)]
    max_pages: Annotated[PositiveInt, Field(le=MAX_PAGES)]
    render_dpi: PositiveInt
    max_page_pixels: Annotated[PositiveInt, Field(le=12_000_000)]
    max_pixel_side: Annotated[PositiveInt, Field(le=6000)]
    concurrent_attempts: Annotated[int, Field(ge=1, le=1)]
    concurrent_workers: Annotated[int, Field(ge=1, le=1)]
    page_deadline_seconds: PositiveNumber
    orientation_trials: Annotated[PositiveInt, Field(le=4)]
    attempt_deadline_seconds: PositiveNumber
    model_call_seconds: PositiveNumber
    connect_seconds: PositiveNumber
    write_seconds: PositiveNumber
    pool_seconds: PositiveNumber
    context_tokens: PositiveInt
    output_reserve_tokens: PositiveInt
    evidence_tokens_per_unit: PositiveInt
    provider_response_bytes: PositiveInt
    shape_repairs_per_unit: Annotated[int, Field(ge=0, le=1)]
    max_vendor_characters: Annotated[PositiveInt, Field(le=MAX_VENDOR_CHARACTERS)]
    max_document_number_characters: Annotated[PositiveInt, Field(le=MAX_DOCUMENT_NUMBER_CHARACTERS)]
    max_description_characters: Annotated[PositiveInt, Field(le=MAX_DESCRIPTION_CHARACTERS)]
    max_raw_text_characters: Annotated[PositiveInt, Field(le=MAX_RAW_TEXT_CHARACTERS)]
    max_page_characters: Annotated[PositiveInt, Field(le=MAX_PAGE_CHARACTERS)]
    max_page_regions: Annotated[PositiveInt, Field(le=MAX_PAGE_REGIONS)]
    max_page_tokens: Annotated[PositiveInt, Field(le=MAX_PAGE_TOKENS)]
    max_document_rows: Annotated[PositiveInt, Field(le=MAX_DOCUMENT_ROWS)]

    @model_validator(mode="after")
    def consistent_budgets(self) -> Self:
        if max(self.page_deadline_seconds, self.model_call_seconds) > self.attempt_deadline_seconds:
            raise ValueError("stage deadlines cannot exceed the whole attempt")
        if (
            max(self.connect_seconds, self.write_seconds, self.pool_seconds)
            > self.model_call_seconds
        ):
            raise ValueError("transport deadlines cannot exceed a model call")
        if self.evidence_tokens_per_unit + self.output_reserve_tokens >= self.context_tokens:
            raise ValueError("context must also leave space for instructions and schema")
        if (
            max(
                self.max_vendor_characters,
                self.max_document_number_characters,
                self.max_description_characters,
            )
            > self.max_raw_text_characters
        ):
            raise ValueError("raw-text cap must accommodate the declared text domains")
        return self

    def require_source_fit(self, *, byte_count: int, page_count: int) -> None:
        _count(byte_count, positive=True)
        _count(page_count, positive=True)
        if byte_count > self.max_upload_bytes or page_count > self.max_pages:
            raise ConfigurationError("source exceeds the profile byte/page limit")

    def require_render_fit(self, *, width: int, height: int) -> None:
        _count(width, positive=True)
        _count(height, positive=True)
        if max(width, height) > self.max_pixel_side or width * height > self.max_page_pixels:
            raise ConfigurationError("render exceeds the profile pixel limit")

    def require_prompt_fit(
        self,
        *,
        rendered_prompt_tokens: int,
        verified_overhead: int,
        evidence_tokens: int,
    ) -> None:
        """Use measured counts on each initial/repair call; this does not verify a tokenizer."""
        for count in (rendered_prompt_tokens, verified_overhead, evidence_tokens):
            _count(count)
        if (
            evidence_tokens > self.evidence_tokens_per_unit
            or evidence_tokens > rendered_prompt_tokens
        ):
            raise ConfigurationError("evidence exceeds its unit or rendered-prompt budget")
        if (
            rendered_prompt_tokens + verified_overhead + self.output_reserve_tokens
            > self.context_tokens
        ):
            raise ConfigurationError("full prompt and fresh output reserve exceed context")


class Conventions(StrictRecord):
    version: Literal["extract-conventions-v1"]
    currencies: Annotated[tuple[CurrencySupport, ...], Field(min_length=1)]
    currency_resolution: Literal["source_only"]
    number_convention: Literal["unambiguous_only", "decimal_point", "decimal_comma"]
    date_convention: Literal["unambiguous_only", "ymd", "dmy", "mdy"]

    @model_validator(mode="after")
    def unique_currencies(self) -> Self:
        if len({item.code for item in self.currencies}) != len(self.currencies):
            raise ValueError("currency declarations must be unique")
        return self


class RoutingPolicy(StrictRecord):
    version: Literal["native-routing-v1"]
    minimum_nonwhitespace_characters: PositiveInt
    minimum_words: PositiveInt
    minimum_printable_fraction: Annotated[FiniteNumber, Field(gt=0, le=1)]
    require_valid_boxes: bool
    reject_corrupt_text: bool

    @model_validator(mode="after")
    def required_safeguards(self) -> Self:
        if not self.require_valid_boxes or not self.reject_corrupt_text:
            raise ValueError("native routing requires valid boxes and corruption checks")
        return self


class LocalAsset(StrictRecord):
    """Declared location/content identity; metadata alone is not an integrity check."""

    name: NonemptyText
    path: NonemptyText
    sha256: Sha256

    @field_validator("path")
    @classmethod
    def absolute_local_path(cls, value: str) -> str:
        if "\x00" in value or not Path(value).is_absolute() or ".." in Path(value).parts:
            raise ValueError("asset requires an explicit absolute local path without traversal")
        return value


class OCRSettings(StrictRecord):
    engine: Literal["paddleocr", "tesseract"]
    language: Literal["en"]
    device: Literal["cpu"]
    nonlinear_unwarping: bool

    @field_validator("nonlinear_unwarping")
    @classmethod
    def no_unproven_geometry(cls, value: bool) -> bool:
        if value:
            raise ValueError("nonlinear unwarping is not approved")
        return value


class UnprovisionedOCR(OCRSettings):
    state: Literal["unprovisioned"]


class DeclaredOCR(OCRSettings):
    state: Literal["declared"]
    runtime_version: NonemptyText
    assets: Annotated[tuple[LocalAsset, ...], Field(min_length=1)]

    @model_validator(mode="after")
    def unique_assets(self) -> Self:
        if len({asset.name for asset in self.assets}) != len(self.assets):
            raise ValueError("OCR asset names must be unique")
        return self


class DisabledModel(StrictRecord):
    provider: Literal["disabled"]


class OllamaSettings(StrictRecord):
    provider: Literal["ollama"]
    endpoint: NonemptyText
    expected_runtime_version: NonemptyText
    model_tag: NonemptyText
    model_digest: Sha256
    tokenizer_repository: NonemptyText
    tokenizer_revision: Annotated[str, StringConstraints(pattern=r"^[a-f0-9]{40}$")]
    tokenizer_implementation: Literal["tokenizers"]
    tokenizer_version: NonemptyText
    assets: Annotated[tuple[LocalAsset, ...], Field(min_length=1)]
    temperature: Annotated[FiniteNumber, Field(ge=0, le=0)]

    @field_validator("endpoint")
    @classmethod
    def numeric_loopback_origin(cls, value: str) -> str:
        # Reject URL parser whitespace/control normalization before using parsed components.
        if any(character.isspace() or ord(character) < 32 for character in value):
            raise ValueError("endpoint contains whitespace or controls")
        url = urlsplit(value)
        address = ipaddress.ip_address(url.hostname or "")
        if (
            url.scheme != "http"
            or not address.is_loopback
            or not url.port
            or url.username is not None
            or url.password is not None
            or url.path
            or "?" in value
            or "#" in value
        ):
            raise ValueError("endpoint must be a numeric HTTP loopback origin with explicit port")
        return value

    @model_validator(mode="after")
    def required_tokenizer_assets(self) -> Self:
        names = [asset.name for asset in self.assets]
        if len(names) != len(set(names)) or set(names) != {
            "tokenizer.json",
            "tokenizer_config.json",
            "config.json",
            "LICENSE",
        }:
            raise ValueError("declare each pinned tokenizer/config/license asset exactly once")
        return self


class ProcessingProfile(StrictRecord):
    version: Literal["extract-profile-v1"]
    profile_id: ProfileId
    mode: Literal["rules", "model"]
    schema_version: Literal["extract-v1"]
    limits: ResourceLimits
    conventions: Conventions
    routing: RoutingPolicy
    ocr: Annotated[UnprovisionedOCR | DeclaredOCR, Field(discriminator="state")]
    model: Annotated[DisabledModel | OllamaSettings, Field(discriminator="provider")]

    @model_validator(mode="after")
    def mode_matches_provider(self) -> Self:
        if (self.mode == "model") != isinstance(self.model, OllamaSettings):
            raise ValueError("model mode requires Ollama; rules mode disables inference")
        return self

    @property
    def configuration_sha256(self) -> str:
        return canonical_sha256(self)

    @property
    def currency_policy(self) -> CurrencyPolicy:
        return CurrencyPolicy(
            policy_sha256=canonical_sha256(self.conventions),
            currencies=self.conventions.currencies,
        )

    def redacted_summary(self) -> dict[str, object]:
        """Operator inspection, never a readiness verdict. Do not use as a processing profile."""
        summary: dict[str, object] = self.model_dump(
            mode="json",
            exclude={"ocr": {"assets"}, "model": {"assets"}},
        )
        summary["configuration_sha256"] = self.configuration_sha256
        summary["currency_policy_sha256"] = self.currency_policy.policy_sha256
        summary["provider_readiness"] = "unverified"
        # Only content identities are safe to show; paths remain in the frozen private profile.
        summary["asset_sha256"] = {
            "ocr": [asset.sha256 for asset in self.ocr.assets]
            if isinstance(self.ocr, DeclaredOCR)
            else [],
            "model": [asset.sha256 for asset in self.model.assets]
            if isinstance(self.model, OllamaSettings)
            else [],
        }
        return summary


def load_profile(path: Path) -> ProcessingProfile:
    """Read only the explicit trusted-operator TOML; no environment/locale or asset lookup.

    Required local capabilities may still be unavailable. Real adapters must check them
    before processing. Errors omit original inputs, including malformed credential URLs.
    """
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
        payload = json.dumps(data, ensure_ascii=False, allow_nan=False)
        return ProcessingProfile.model_validate_json(payload)
    except (OSError, ValueError, TypeError):
        raise ConfigurationError(
            "invalid profile: check its required fields and finite bounds"
        ) from None
