"""Trusted per-page heuristic and OCR adaptation; no acquisition, tuning or semantic verdict."""

import re
from typing import Final, Literal
from uuid import UUID, uuid4

from extraction_workbench.adapters.ocr import AlignedCapture, OCRInput, OCRTrials
from extraction_workbench.config import ProcessingProfile, RoutingPolicy
from extraction_workbench.contracts import (
    PageObservation,
    RawSpan,
    RoutingSignals,
    Sha256,
    SourceRegion,
    StrictRecord,
    TextToken,
)
from extraction_workbench.evidence import canonical_box

ROUTING_VERSION: Final = "extract-routing-v1"


class RoutingError(ValueError):
    def __init__(
        self,
        code: str,
        *,
        limit_name: str | None = None,
        configured_limit: int | None = None,
        observed_value: int | None = None,
    ) -> None:
        self.code, self.limit_name = code, limit_name
        self.configured_limit, self.observed_value = configured_limit, observed_value
        super().__init__(code)


class RoutingDecision(StrictRecord):
    version: Literal["extract-routing-v1"]
    method: Literal["native", "ocr"]
    policy: RoutingPolicy
    signals: RoutingSignals
    failures: tuple[str, ...]


class RoutingRecord(StrictRecord):
    version: Literal["extract-routing-v1"]
    source_sha256: Sha256
    document_id: UUID
    attempt_id: UUID
    observation_id: UUID
    page_number: int
    configuration_sha256: Sha256
    native: PageObservation
    decision: RoutingDecision
    configured_engine: str


class BoundOCRTrials(StrictRecord):
    version: Literal["extract-ocr-trials-bound-v1"]
    source_sha256: Sha256
    document_id: UUID
    attempt_id: UUID
    observation_id: UUID
    page_number: int
    input: OCRInput
    trials: OCRTrials | None
    error_code: str | None
    diagnostic_type: str | None


def decide_native(page: PageObservation, raw_text: str, policy: RoutingPolicy) -> RoutingDecision:
    try:
        page = PageObservation.model_validate(page)
        policy = RoutingPolicy.model_validate(policy)
        signals = page.routing_signals
        if page.method != "native" or page.geometry is None or signals is None:
            raise RoutingError("invalid_routing_input")
        failures = []
        if signals.nonspace_characters < policy.minimum_nonwhitespace_characters:
            failures.append("too_few_characters")
        if signals.word_count < policy.minimum_words:
            failures.append("too_few_words")
        if signals.printable_ratio < policy.minimum_printable_fraction:
            failures.append("unprintable_native_text")
        if signals.invalid_boxes:
            failures.append("invalid_native_boxes")
        if (
            "\ufffd" in raw_text
            or "(cid:" in raw_text
            or any(not c.isprintable() and not c.isspace() for c in raw_text)
        ):
            failures.append("corrupt_native_text")
        if not page.regions and not failures:
            failures.append("no_native_regions")
        return RoutingDecision(
            version=ROUTING_VERSION,
            method="ocr" if failures else "native",
            policy=policy,
            signals=signals,
            failures=tuple(failures),
        )
    except RoutingError:
        raise
    except (ValueError, TypeError):
        raise RoutingError("invalid_routing_input") from None


def adapt_ocr(
    native: PageObservation, aligned: AlignedCapture, binding: OCRInput, profile: ProcessingProfile
) -> PageObservation:
    """Mint host IDs; line polygons remain line polygons and token spans stay exact."""
    try:
        native = PageObservation.model_validate(native)
        aligned = AlignedCapture.model_validate(aligned)
        binding = OCRInput.model_validate(binding)
        profile = ProcessingProfile.model_validate(profile)
        if (
            binding != aligned.geometry.input
            or binding.state != "rendered_bitmap"
            or binding.geometry != native.geometry
            or binding.page_number != native.page_number
            or native.method != "native"
            or native.state != "observing"
            or native.routing_signals is None
        ):
            raise RoutingError("invalid_evidence")
        if len(aligned.regions) != len(aligned.raw.regions):
            raise RoutingError("invalid_evidence")
        for name, count in (
            ("max_page_regions", len(aligned.raw.regions)),
            ("max_page_characters", sum(len(r.text or "") for r in aligned.raw.regions)),
        ):
            maximum = getattr(profile.limits, name)
            if count > maximum:
                raise RoutingError(
                    "observation_limit_exceeded",
                    limit_name=name,
                    configured_limit=maximum,
                    observed_value=count,
                )
        regions = []
        ordered = []
        orders = set()
        for index, (raw, derived) in enumerate(
            zip(aligned.raw.regions, aligned.regions, strict=True)
        ):
            if raw.detector_index != index or derived.detector_index != index:
                raise RoutingError("invalid_evidence")
            if canonical_box(derived.source_polygon, binding.geometry) != derived.canonical_bbox:
                raise RoutingError("invalid_evidence")
            region = SourceRegion(
                region_id=uuid4(),
                observation_id=native.observation_id,
                raw_polygon=derived.source_polygon,
                canonical_bbox=derived.canonical_bbox,
                text=raw.text,
                recognition_score=raw.score,
            )
            regions.append(region)
            if raw.text is None:
                if raw.recognition_order is not None:
                    raise RoutingError("invalid_ocr_response")
            else:
                if raw.recognition_order is None or raw.recognition_order in orders:
                    raise RoutingError("invalid_ocr_response")
                orders.add(raw.recognition_order)
                ordered.append((raw.recognition_order, region))
        tokens: list[TextToken] = []
        texts = []
        for _, region in sorted(ordered, key=lambda item: item[0]):
            assert region.text is not None
            texts.append(region.text)
            for match in re.finditer(r"\S+", region.text):
                tokens.append(
                    TextToken(
                        token_id=uuid4(),
                        region_id=region.region_id,
                        source_order=len(tokens),
                        text=match.group(),
                        raw_span=RawSpan(start=match.start(), end=match.end()),
                    )
                )
                if len(tokens) > profile.limits.max_page_tokens:
                    raise RoutingError(
                        "observation_limit_exceeded",
                        limit_name="max_page_tokens",
                        configured_limit=profile.limits.max_page_tokens,
                        observed_value=len(tokens),
                    )
        page_text = "\n".join(texts)
        count = max(len(page_text), sum(len(r.text or "") for r in regions))
        if count > profile.limits.max_page_characters:
            raise RoutingError(
                "observation_limit_exceeded",
                limit_name="max_page_characters",
                configured_limit=profile.limits.max_page_characters,
                observed_value=count,
            )
        if not tokens:
            raise RoutingError("no_usable_text")
        return PageObservation.model_validate(
            {
                **native.model_dump(),
                "method": "paddleocr",
                "text": page_text,
                "regions": tuple(regions),
                "tokens": tuple(tokens),
                "routing_signals": native.routing_signals.model_copy(
                    update={"reason": "ocr_selected_native_unusable_v1"}
                ),
            }
        )
    except RoutingError:
        raise
    except (ValueError, TypeError, ArithmeticError):
        raise RoutingError("invalid_evidence") from None
