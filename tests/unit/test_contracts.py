"""Focused contract faults; synthetic records are not extraction-quality fixtures."""

import copy
import json
from typing import Any
from uuid import UUID

import pytest
from pydantic import ValidationError

from extraction_workbench.contracts import (
    Attempt,
    CandidateEnvelope,
    CandidateExtraction,
    CanonicalBox,
    DescriptionField,
    DocumentDateField,
    DocumentNumberField,
    MappingUnit,
    ModelCall,
    MoneyField,
    PageObservation,
    QuantityField,
    SourceObject,
    Usage,
    VendorField,
)


def uid(number: int) -> str:
    return str(UUID(int=number))


def reference(index: int = 0) -> dict[str, Any]:
    return {
        "document_sha256": "a" * 64,
        "attempt_id": uid(2),
        "observation_id": uid(3),
        "page_number": 1,
        "region_id": uid(10 + index),
        "token_ids": [uid(20 + index)],
        "raw_span": {"start": 0, "end": len(["Invoice", "ACME", "0.00"][index])},
        "method": "native",
        "unit_id": None,
        "call_id": None,
    }


def proposal(value: str | None = None, index: int = 1) -> dict[str, Any]:
    return {
        "value": value,
        "status": "missing" if value is None else "extracted",
        "raw_text": None if value is None else value,
        "evidence": [] if value is None else [reference(index)],
        "normalization_rule": None,
    }


def failure(code: str = "stage_timeout") -> dict[str, Any]:
    return {
        "code": code,
        "message": "Controlled failure",
        "stage": "observation",
        "document_id": uid(1),
        "attempt_id": uid(2),
        "page_number": 1,
        "unit_id": None,
        "limit_name": None,
        "configured_limit": None,
        "observed_value": None,
        "retryable": False,
    }


def page() -> dict[str, Any]:
    texts = ["Invoice", "ACME", "0.00"]
    return {
        "observation_id": uid(3),
        "attempt_id": uid(2),
        "page_number": 1,
        "state": "observed",
        "method": "native",
        "routing_signals": {
            "nonspace_characters": 15,
            "word_count": 3,
            "printable_ratio": 1.0,
            "invalid_boxes": 0,
            "reason": "Controlled native observation",
        },
        "geometry": {
            "source_width": 100.0,
            "source_height": 100.0,
            "source_frame": "pdf_top_left_points",
            "crop_box": [0.0, 0.0, 100.0, 100.0],
            "rotation": 0,
            "bitmap_width": 100,
            "bitmap_height": 100,
            "render_dpi": 200,
            "source_to_canonical": {"a": 0.01, "b": 0.0, "c": 0.0, "d": 0.01, "e": 0.0, "f": 0.0},
            "preprocessing_transforms": [],
            "orientation_normalized": False,
        },
        "text": "\n".join(texts),
        "regions": [
            {
                "region_id": uid(10 + n),
                "observation_id": uid(3),
                "raw_polygon": [
                    {"x": 0.0, "y": float(n * 20)},
                    {"x": 50.0, "y": float(n * 20)},
                    {"x": 50.0, "y": float(n * 20 + 10)},
                    {"x": 0.0, "y": float(n * 20 + 10)},
                ],
                "canonical_bbox": {"x0": 0.0, "y0": n * 0.2, "x1": 0.5, "y1": n * 0.2 + 0.1},
                "text": text,
                "recognition_score": None,
            }
            for n, text in enumerate(texts)
        ],
        "tokens": [
            {
                "token_id": uid(20 + n),
                "region_id": uid(10 + n),
                "source_order": n,
                "text": text,
                "raw_span": {"start": 0, "end": len(text)},
            }
            for n, text in enumerate(texts)
        ],
        "source_artifact_ids": [uid(90)],
        "error": None,
    }


def unit() -> dict[str, Any]:
    return {
        "unit_id": uid(30),
        "attempt_id": uid(2),
        "primary_page": 1,
        "page_numbers": [1],
        "kind": "header",
        "expected_roles": ["document_type", "vendor_name"],
        "primary_region_ids": [uid(10), uid(11), uid(12)],
        "primary_token_ids": [uid(20), uid(21), uid(22)],
        "context_token_ids": [],
        "input_sha256": "b" * 64,
        "state": "mapped",
        "error": None,
    }


def candidate() -> dict[str, Any]:
    return {
        "schema_version": "extract-v1",
        "document_id": uid(1),
        "document_type": "invoice",
        "document_type_evidence": [reference()],
        "extraction_id": uid(40),
        "pipeline_id": "c" * 64,
        "attempt_id": uid(2),
        "vendor_name": proposal("ACME"),
        "document_number": proposal(),
        "document_date": proposal(),
        "currency": proposal(),
        "line_items": [],
        "printed_subtotal": proposal(),
        "printed_tax": proposal(),
        "printed_total": proposal(),
        "page_outcomes": [
            {
                "observation_id": uid(3),
                "attempt_id": uid(2),
                "page_number": 1,
                "state": "observed",
                "method": "native",
                "error": None,
            }
        ],
        "findings": [],
        "processing_outcome": "complete",
        "proposal_only": True,
    }


def envelope() -> dict[str, Any]:
    return {
        "source": {
            "content_sha256": "a" * 64,
            "byte_count": 100,
            "detected_media_type": "application/pdf",
            "artifact_id": uid(90),
            "page_count": 1,
        },
        "document": {
            "document_id": uid(1),
            "source_sha256": "a" * 64,
            "original_filename": "controlled.pdf",
            "created_at": "2026-10-18T00:00:00Z",
        },
        "attempt": {
            "attempt_id": uid(2),
            "document_id": uid(1),
            "retry_of_attempt_id": None,
            "profile_id": "controlled-rules",
            "configuration_sha256": "d" * 64,
            "version_manifest": {
                "pipeline_id": "c" * 64,
                "identities": [
                    {"component": "schema", "version": "extract-v1", "content_sha256": None}
                ],
            },
            "state": "succeeded",
            "started_at": "2026-10-18T00:00:01Z",
            "finished_at": "2026-10-18T00:00:02Z",
            "reason": None,
        },
        "observations": [page()],
        "units": [unit()],
        "model_calls": [],
        "mode": "rules",
        "currency_policy": {
            "policy_sha256": "e" * 64,
            "currencies": [{"code": "USD", "minor_units": 2}],
        },
        "candidate_record": {
            "candidate_id": uid(40),
            "attempt_id": uid(2),
            "schema_version": "extract-v1",
            "candidate_artifact_id": uid(91),
            "proposal_only": True,
        },
        "candidate": candidate(),
    }


def call(number: int = 1) -> dict[str, Any]:
    return {
        "call_id": uid(50 + number),
        "unit_id": uid(30),
        "call_number": number,
        "unit_input_sha256": "b" * 64,
        "model_sha256": "f" * 64,
        "prompt_sha256": "1" * 64,
        "schema_sha256": "2" * 64,
        "request_artifact_id": uid(60 + number),
        "response_artifact_id": uid(70 + number),
        "usage": {"input_tokens": None, "output_tokens": None},
        "duration": 0.1,
        "finish_reason": "stop",
        "error": None,
        "validation_error_kind": None,
    }


def test_complete_candidate_round_trips_without_dropping_null_keys() -> None:
    result = CandidateEnvelope.model_validate_json(json.dumps(envelope()))
    output = json.loads(result.candidate.model_dump_json())
    assert output["printed_tax"] == proposal()
    assert output["proposal_only"] is True
    assert CandidateEnvelope.model_validate_json(result.model_dump_json()) == result


@pytest.mark.parametrize("key", ["value", "status", "raw_text", "evidence", "normalization_rule"])
def test_required_nullable_field_keys_cannot_be_omitted(key: str) -> None:
    data = proposal()
    del data[key]
    with pytest.raises(ValidationError):
        MoneyField.model_validate_json(json.dumps(data))


@pytest.mark.parametrize("value", [0, 0.0, True, "1e2", "NaN", "Infinity", "1.234", "01.00"])
def test_money_rejects_coercion_and_unsupported_encodings(value: object) -> None:
    data = proposal("0.00", 2)
    data["value"] = value
    with pytest.raises(ValidationError):
        MoneyField.model_validate_json(json.dumps(data))


def test_missing_tax_and_source_supported_zero_remain_distinct() -> None:
    missing = MoneyField.model_validate_json(json.dumps(proposal()))
    zero = MoneyField.model_validate_json(json.dumps(proposal("0.00", 2)))
    assert missing.value is None and missing.evidence == ()
    assert zero.value == "0.00" and len(zero.evidence) == 1


@pytest.mark.parametrize("status", ["missing", "unreadable", "ambiguous", "derived", "guessed"])
def test_unresolved_or_reserved_status_cannot_carry_a_value(status: str) -> None:
    data = proposal("0.00", 2)
    data["status"] = status
    with pytest.raises(ValidationError):
        MoneyField.model_validate_json(json.dumps(data))


def test_unreadable_region_needs_no_recognized_token() -> None:
    data = proposal()
    data.update(status="unreadable", evidence=[reference(2)])
    data["evidence"][0].update(token_ids=[], raw_span=None)
    assert MoneyField.model_validate_json(json.dumps(data)).value is None


def test_ambiguous_date_preserves_observable_text_and_evidence() -> None:
    data = proposal("01/02/2026")
    data.update(value=None, status="ambiguous")
    result = DocumentDateField.model_validate_json(json.dumps(data))
    assert result.raw_text == "01/02/2026" and result.value is None


@pytest.mark.parametrize("value", ["2026-02-30", "01/02/2026", "2026-1-02"])
def test_extracted_date_must_be_a_valid_canonical_date(value: str) -> None:
    with pytest.raises(ValidationError):
        DocumentDateField.model_validate_json(json.dumps(proposal(value)))


def test_quantity_preserves_observed_precision() -> None:
    result = QuantityField.model_validate_json(json.dumps(proposal("-2.500")))
    assert result.value == "-2.500"


@pytest.mark.parametrize("length,accepted", [(512, True), (513, False)])
def test_vendor_limit_is_inclusive_without_trimming(length: int, accepted: bool) -> None:
    data = json.dumps(proposal("A" * length))
    if accepted:
        assert len(VendorField.model_validate_json(data).value or "") == length
    else:
        with pytest.raises(ValidationError):
            VendorField.model_validate_json(data)


def test_raw_text_limit_is_inclusive() -> None:
    data = proposal()
    data.update(status="unreadable", raw_text="x" * 16_384, evidence=[reference()])
    assert len(MoneyField.model_validate_json(json.dumps(data)).raw_text or "") == 16_384
    data["raw_text"] += "x"
    with pytest.raises(ValidationError):
        MoneyField.model_validate_json(json.dumps(data))


@pytest.mark.parametrize("extra", [{"approved": True}, {"value": "0.00", "confidence": 1.0}])
def test_unknown_field_keys_are_rejected(extra: dict[str, object]) -> None:
    data = proposal()
    data.update(extra)
    with pytest.raises(ValidationError):
        MoneyField.model_validate_json(json.dumps(data))


@pytest.mark.parametrize(
    "updates",
    [{"x0": -0.1}, {"x1": 1.1}, {"x0": 0.5, "x1": 0.5}, {"x1": float("inf")}, {"x0": True}],
)
def test_malformed_geometry_is_rejected(updates: dict[str, object]) -> None:
    data = {"x0": 0.0, "y0": 0.0, "x1": 1.0, "y1": 1.0} | updates
    with pytest.raises(ValidationError):
        CanonicalBox.model_validate_json(json.dumps(data))


@pytest.mark.parametrize("path", ["document_id", "attempt_id", "pipeline_id"])
def test_foreign_candidate_identity_is_rejected(path: str) -> None:
    data = envelope()
    data["candidate"][path] = "9" * 64 if path == "pipeline_id" else uid(999)
    with pytest.raises(ValidationError):
        CandidateEnvelope.model_validate_json(json.dumps(data))


@pytest.mark.parametrize("key", ["region_id", "token_ids", "document_sha256", "observation_id"])
def test_unknown_or_foreign_evidence_is_rejected(key: str) -> None:
    data = envelope()
    ref = data["candidate"]["vendor_name"]["evidence"][0]
    ref[key] = (
        [uid(999)] if key == "token_ids" else ("9" * 64 if key == "document_sha256" else uid(999))
    )
    with pytest.raises(ValidationError):
        CandidateEnvelope.model_validate_json(json.dumps(data))


def test_failed_page_or_missing_required_page_prevents_complete_candidate() -> None:
    data = envelope()
    data["observations"][0].update(state="failed", error=failure())
    with pytest.raises(ValidationError):
        CandidateEnvelope.model_validate_json(json.dumps(data))
    data = envelope()
    data["source"]["page_count"] = 2
    with pytest.raises(ValidationError):
        CandidateEnvelope.model_validate_json(json.dumps(data))


def test_invalid_token_text_or_span_is_rejected_at_observation_boundary() -> None:
    data = page()
    data["tokens"][0]["text"] = "Not printed"
    with pytest.raises(ValidationError):
        PageObservation.model_validate_json(json.dumps(data))


def test_unit_coverage_cannot_drop_or_duplicate_source() -> None:
    data = envelope()
    data["units"][0]["primary_token_ids"].pop()
    with pytest.raises(ValidationError):
        CandidateEnvelope.model_validate_json(json.dumps(data))
    data = envelope()
    other = copy.deepcopy(data["units"][0])
    other["unit_id"] = uid(999)
    data["units"].append(other)
    with pytest.raises(ValidationError):
        CandidateEnvelope.model_validate_json(json.dumps(data))


def test_currency_requires_the_declared_supported_two_decimal_policy() -> None:
    data = envelope()
    data["candidate"]["currency"] = proposal("EUR")
    with pytest.raises(ValidationError):
        CandidateEnvelope.model_validate_json(json.dumps(data))
    data["currency_policy"]["currencies"].append({"code": "EUR", "minor_units": 2})
    assert CandidateEnvelope.model_validate_json(json.dumps(data)).candidate.currency.value == "EUR"


def test_different_positions_preserve_identical_legitimate_rows() -> None:
    data = envelope()
    row_unit = copy.deepcopy(unit())
    row_unit.update(
        unit_id=uid(31),
        kind="table",
        expected_roles=["description"],
        primary_region_ids=[],
        primary_token_ids=[],
    )
    data["units"].append(row_unit)
    for n in range(2):
        ref = reference()
        ref["region_id"] = uid(100 + n)
        ref.update(token_ids=[], raw_span={"start": 0, "end": 4})
        description = proposal("Bolt")
        description["evidence"] = [ref]
        region = copy.deepcopy(data["observations"][0]["regions"][0])
        region.update(region_id=uid(100 + n), text="Bolt")
        region["canonical_bbox"].update(y0=0.7 + n * 0.1, y1=0.75 + n * 0.1)
        region["raw_polygon"] = [
            {"x": 0.0, "y": 70.0 + n * 10},
            {"x": 50.0, "y": 70.0 + n * 10},
            {"x": 50.0, "y": 75.0 + n * 10},
            {"x": 0.0, "y": 75.0 + n * 10},
        ]
        data["observations"][0]["regions"].append(region)
        data["observations"][0]["text"] += "\nBolt"
        row_unit["primary_region_ids"].append(uid(100 + n))
        data["candidate"]["line_items"].append(
            {
                "row_id": uid(200 + n),
                "source_order": n,
                "page_numbers": [1],
                "evidence": [ref],
                "description": description,
                "quantity": proposal(),
                "unit_price": proposal(),
                "printed_line_total": proposal(),
            }
        )
    result = CandidateEnvelope.model_validate_json(json.dumps(data)).candidate
    assert len(result.line_items) == 2
    assert result.line_items[0].description.value == result.line_items[1].description.value


@pytest.mark.parametrize("value", [False, 1, "true"])
def test_proposal_only_must_be_a_true_boolean(value: object) -> None:
    data = candidate()
    data["proposal_only"] = value
    with pytest.raises(ValidationError):
        CandidateExtraction.model_validate_json(json.dumps(data))


def test_attempt_requires_utc_and_a_nonself_retry_identity() -> None:
    data = envelope()["attempt"]
    data["started_at"] = "2026-10-18T01:00:01+01:00"
    with pytest.raises(ValidationError):
        Attempt.model_validate_json(json.dumps(data))
    data = envelope()["attempt"]
    data["retry_of_attempt_id"] = data["attempt_id"]
    with pytest.raises(ValidationError):
        Attempt.model_validate_json(json.dumps(data))


@pytest.mark.parametrize("value", [0, 3, True, "1"])
def test_model_call_number_is_strict_and_bounded(value: object) -> None:
    data = call()
    data["call_number"] = value
    with pytest.raises(ValidationError):
        ModelCall.model_validate_json(json.dumps(data))


def test_unknown_usage_is_null_and_negative_or_boolean_usage_fails() -> None:
    assert (
        Usage.model_validate_json('{"input_tokens":null,"output_tokens":null}').input_tokens is None
    )
    for value in [-1, True]:
        with pytest.raises(ValidationError):
            Usage.model_validate_json(json.dumps({"input_tokens": value, "output_tokens": 0}))


def test_model_repair_uses_the_same_unit_and_only_shape_errors() -> None:
    data = envelope()
    data["mode"] = "model"
    first = call()
    first.update(error=failure("invalid_model_output"), validation_error_kind="syntax")
    data["model_calls"] = [first, call(2)]
    for ref in [
        data["candidate"]["document_type_evidence"][0],
        data["candidate"]["vendor_name"]["evidence"][0],
    ]:
        ref.update(unit_id=uid(30), call_id=uid(52))
    assert len(CandidateEnvelope.model_validate_json(json.dumps(data)).model_calls) == 2
    data["model_calls"][0]["validation_error_kind"] = "invalid_evidence"
    with pytest.raises(ValidationError):
        CandidateEnvelope.model_validate_json(json.dumps(data))


def test_missing_unit_state_or_source_hash_is_not_coerced() -> None:
    data = unit()
    data["state"] = "done"
    with pytest.raises(ValidationError):
        MappingUnit.model_validate_json(json.dumps(data))
    data = envelope()["source"]
    data["content_sha256"] = "not-a-hash"
    with pytest.raises(ValidationError):
        SourceObject.model_validate_json(json.dumps(data))


def test_semantically_wrong_but_existing_span_is_not_a_correctness_verdict() -> None:
    data = envelope()
    # The printed zero is real, but it does not support the vendor's meaning.
    data["candidate"]["vendor_name"] = proposal("0.00", 2)
    result = CandidateEnvelope.model_validate_json(json.dumps(data))
    assert result.candidate.vendor_name.value == "0.00"


def test_records_and_nested_collections_are_immutable() -> None:
    result = CandidateEnvelope.model_validate_json(json.dumps(envelope()))
    assert isinstance(result.observations, tuple)
    assert isinstance(result.candidate.vendor_name.evidence, tuple)
    with pytest.raises(ValidationError):
        result.candidate.proposal_only = False


@pytest.mark.parametrize("model,limit", [(DocumentNumberField, 128), (DescriptionField, 4_096)])
def test_other_source_text_limits_are_inclusive(model: Any, limit: int) -> None:
    assert len(model.model_validate_json(json.dumps(proposal("x" * limit))).value) == limit
    with pytest.raises(ValidationError):
        model.model_validate_json(json.dumps(proposal("x" * (limit + 1))))


def test_page_text_limit_is_inclusive() -> None:
    data = page()
    data["text"] = "x" * 200_000
    assert len(PageObservation.model_validate_json(json.dumps(data)).text or "") == 200_000
    data["text"] += "x"
    with pytest.raises(ValidationError):
        PageObservation.model_validate_json(json.dumps(data))


def test_page_region_limit_is_inclusive() -> None:
    data = page()
    template = copy.deepcopy(data["regions"][0])
    template["text"] = "x"
    data["regions"] = [dict(template, region_id=uid(1_000 + n)) for n in range(10_000)]
    data["tokens"] = []
    data["text"] = "x" * 10_000
    assert len(PageObservation.model_validate_json(json.dumps(data)).regions) == 10_000
    data["regions"].append(dict(template, region_id=uid(99_999)))
    with pytest.raises(ValidationError) as error:
        PageObservation.model_validate_json(json.dumps(data))
    assert any(item["type"] == "too_long" for item in error.value.errors())


def test_page_token_limit_is_inclusive() -> None:
    data = page()
    template = copy.deepcopy(data["regions"][0])
    template["text"] = "abcde"
    data["regions"] = [dict(template, region_id=uid(1_000 + n)) for n in range(10_000)]
    data["text"] = "abcde" * 10_000
    data["tokens"] = [
        {
            "token_id": uid(20_000 + n),
            "region_id": uid(1_000 + n // 5),
            "source_order": n,
            "text": "abcde"[n % 5],
            "raw_span": {"start": n % 5, "end": n % 5 + 1},
        }
        for n in range(50_000)
    ]
    assert len(PageObservation.model_validate_json(json.dumps(data)).tokens) == 50_000
    data["tokens"].append(dict(data["tokens"][0], token_id=uid(999_999), source_order=50_000))
    with pytest.raises(ValidationError) as error:
        PageObservation.model_validate_json(json.dumps(data))
    assert any(item["type"] == "too_long" for item in error.value.errors())


def test_row_limit_is_inclusive_and_cannot_silently_clip() -> None:
    data = candidate()
    for n in range(1_000):
        ref = reference()
        ref.update(region_id=uid(1_000 + n), token_ids=[], raw_span={"start": 0, "end": 4})
        description = proposal("Bolt")
        description["evidence"] = [ref]
        data["line_items"].append(
            {
                "row_id": uid(2_000 + n),
                "source_order": n,
                "page_numbers": [1],
                "evidence": [ref],
                "description": description,
                "quantity": proposal(),
                "unit_price": proposal(),
                "printed_line_total": proposal(),
            }
        )
    assert len(CandidateExtraction.model_validate_json(json.dumps(data)).line_items) == 1_000
    extra = copy.deepcopy(data["line_items"][-1])
    extra.update(row_id=uid(99_999), source_order=1_000)
    data["line_items"].append(extra)
    with pytest.raises(ValidationError) as error:
        CandidateExtraction.model_validate_json(json.dumps(data))
    assert any(item["type"] == "too_long" for item in error.value.errors())


def test_extracted_value_cannot_use_only_an_unrecognized_region() -> None:
    data = proposal("ACME")
    data["evidence"][0].update(token_ids=[], raw_span=None)
    with pytest.raises(ValidationError):
        VendorField.model_validate_json(json.dumps(data))


def test_model_cannot_cite_known_but_unsupplied_source() -> None:
    data = envelope()
    data["mode"] = "model"
    data["units"][0].update(
        primary_region_ids=[uid(10), uid(11)], primary_token_ids=[uid(20), uid(21)]
    )
    other = copy.deepcopy(unit())
    other.update(
        unit_id=uid(31),
        kind="totals",
        expected_roles=["printed_tax"],
        primary_region_ids=[uid(12)],
        primary_token_ids=[uid(22)],
    )
    data["units"].append(other)
    other_call = call()
    other_call.update(call_id=uid(55), unit_id=uid(31))
    data["model_calls"] = [call(), other_call]
    data["candidate"]["document_type_evidence"][0].update(unit_id=uid(30), call_id=uid(51))
    wrong_scope = proposal("0.00", 2)
    wrong_scope["evidence"][0].update(unit_id=uid(30), call_id=uid(51))
    data["candidate"]["vendor_name"] = wrong_scope
    with pytest.raises(ValidationError):
        CandidateEnvelope.model_validate_json(json.dumps(data))


def test_host_classification_does_not_need_fake_model_provenance() -> None:
    data = envelope()
    data["mode"] = "model"
    data["model_calls"] = [call()]
    data["candidate"]["vendor_name"]["evidence"][0].update(unit_id=uid(30), call_id=uid(51))
    result = CandidateEnvelope.model_validate_json(json.dumps(data))
    assert result.candidate.document_type_evidence[0].call_id is None
    data["candidate"]["vendor_name"]["evidence"][0].update(unit_id=None, call_id=None)
    with pytest.raises(ValidationError):
        CandidateEnvelope.model_validate_json(json.dumps(data))


def test_source_limit_is_checked_before_whitespace_normalization() -> None:
    data = proposal("ACME")
    data.update(raw_text=" " * 510 + "ACME", normalization_rule="whitespace-v1")
    with pytest.raises(ValidationError):
        VendorField.model_validate_json(json.dumps(data))


def test_printed_validation_errors_hide_raw_input() -> None:
    data = proposal("PRIVATE_SOURCE_CONTENT")
    data["status"] = "unsupported"
    with pytest.raises(ValidationError) as error:
        VendorField.model_validate_json(json.dumps(data))
    assert "PRIVATE_SOURCE_CONTENT" not in str(error.value)


def test_model_cannot_assign_a_role_outside_the_declared_unit() -> None:
    data = envelope()
    data["mode"] = "model"
    data["model_calls"] = [call()]
    data["units"][0]["expected_roles"] = ["printed_total"]
    data["candidate"]["vendor_name"]["evidence"][0].update(unit_id=uid(30), call_id=uid(51))
    with pytest.raises(ValidationError):
        CandidateEnvelope.model_validate_json(json.dumps(data))


def test_changed_source_text_requires_normalization_provenance() -> None:
    data = proposal("ACME")
    data["raw_text"] = " ACME "
    with pytest.raises(ValidationError):
        VendorField.model_validate_json(json.dumps(data))
    data["normalization_rule"] = "whitespace-v1"
    assert VendorField.model_validate_json(json.dumps(data)).value == "ACME"
