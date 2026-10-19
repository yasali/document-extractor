"""Fabricated saved predictions test scorer contracts, never extraction quality."""

import json
from uuid import UUID, uuid4

import pytest
from pydantic import ValidationError

from extraction_workbench.contracts import CandidateExtraction, Failure, Usage, VersionManifest
from extraction_workbench.evaluation import (
    SCORER_VERSION,
    ExpectedCase,
    SavedPrediction,
    ScoreDataset,
    ScoreDocument,
    ScoreField,
    ScoreIdentity,
    ScoreRow,
    score,
)


def field(value=None, status=None):
    return ScoreField(value=value, status=status or ("missing" if value is None else "extracted"))


def row(description="Service", amount="20.00", order=0):
    return ScoreRow(
        source_order=order,
        description=field(description),
        quantity=field("1"),
        unit_price=field(amount),
        printed_line_total=field(amount),
    )


def document(rows=None, **changes):
    values = dict(
        document_type="invoice",
        vendor_name=field("Example Ltd"),
        document_number=field("INV-1"),
        document_date=field("2026-10-19"),
        currency=field("USD"),
        printed_subtotal=field("20.00"),
        printed_tax=field(),
        printed_total=field("999.00"),  # Preserve printed error, do not recompute it.
        line_items=(row(),) if rows is None else tuple(rows),
    )
    return ScoreDocument(**(values | changes))


def case(number=1, expected=None, **changes):
    values = dict(
        case_id=f"synthetic-{number}",
        source_sha256=f"{number:064x}",
        family="example-a",
        source_kind="native",
        smoke=True,
        label_version="observable-labels-v1",
        label_sha256="b" * 64,
        expected=expected or document(),
    )
    return ExpectedCase(**(values | changes))


def dataset(*cases):
    return ScoreDataset(dataset_sha256="d" * 64, cases=cases or (case(),))


def identity(**changes):
    return ScoreIdentity(
        **(
            dict(
                run_id=uuid4(),
                dataset_sha256="d" * 64,
                configuration_sha256="c" * 64,
                code_identity="fabricated-test-code",
                mode="rules",
                report_artifact_id=uuid4(),
                scorer_version="extract-scorer-v1",
                label_version="observable-labels-v1",
            )
            | changes
        )
    )


def candidate(expected_case, doc):
    """Construct a saved strict candidate independently of the scorer's projection."""
    document_id, attempt_id, observation_id = UUID(int=1), UUID(int=2), UUID(int=3)

    def ref(index=0):
        return dict(
            document_sha256=expected_case.source_sha256,
            attempt_id=str(attempt_id),
            observation_id=str(observation_id),
            page_number=1,
            region_id=str(UUID(int=100 + index)),
            token_ids=[],
            raw_span=dict(start=0, end=1),
            method="native",
            unit_id=None,
            call_id=None,
        )

    def proposal(item):
        return dict(
            value=item.value,
            status=item.status,
            raw_text=item.value
            if item.value is not None
            else ("uncertain" if item.status == "ambiguous" else None),
            evidence=[] if item.status == "missing" else [ref()],
            normalization_rule=None,
        )

    fields = {
        name: proposal(getattr(doc, name))
        for name in (
            "vendor_name",
            "document_number",
            "document_date",
            "currency",
            "printed_subtotal",
            "printed_tax",
            "printed_total",
        )
    }
    rows = [
        dict(
            row_id=str(uuid4()),
            source_order=r.source_order,
            page_numbers=[1],
            evidence=[ref(i + 1)],
            **{
                name: proposal(getattr(r, name))
                for name in (
                    "description",
                    "quantity",
                    "unit_price",
                    "printed_line_total",
                )
            },
        )
        for i, r in enumerate(doc.line_items)
    ]
    return CandidateExtraction.model_validate_json(
        json.dumps(
            dict(
                schema_version="extract-v1",
                document_id=str(document_id),
                document_type=doc.document_type,
                document_type_evidence=[ref()],
                extraction_id=str(uuid4()),
                pipeline_id="e" * 64,
                attempt_id=str(attempt_id),
                **fields,
                line_items=rows,
                page_outcomes=[
                    dict(
                        observation_id=str(observation_id),
                        attempt_id=str(attempt_id),
                        page_number=1,
                        state="observed",
                        method="native",
                        error=None,
                    )
                ],
                findings=[],
                processing_outcome="complete",
                proposal_only=True,
            )
        )
    )


def prediction(expected_case=None, doc=None, state="succeeded", **changes):
    expected_case = expected_case or case()
    result = (
        candidate(expected_case, doc or expected_case.expected) if state == "succeeded" else None
    )
    error = (
        None
        if result
        else Failure(
            code="controlled_failure",
            message="Fabricated test failure",
            stage="mapping",
            document_id=UUID(int=1),
            attempt_id=UUID(int=2),
            page_number=None,
            unit_id=None,
            limit_name=None,
            configured_limit=None,
            observed_value=None,
            retryable=False,
        )
    )
    values = dict(
        case_id=expected_case.case_id,
        source_sha256=expected_case.source_sha256,
        configuration_sha256="c" * 64,
        code_identity="fabricated-test-code",
        mode="rules",
        execution_kind="simulated",
        document_id=UUID(int=1),
        attempt_id=UUID(int=2),
        state=state,
        candidate=result,
        error=error,
        duration=None,
        usage=Usage(input_tokens=None, output_tokens=None),
        trace_artifact_ids=(),
        version_manifest=VersionManifest.model_validate_json(
            '{"pipeline_id":"' + "e" * 64 + '","identities":'
            '[{"component":"schema","version":"extract-v1","content_sha256":null}]}'
        ),
    )
    return SavedPrediction(**(values | changes))


def counts(report):
    return {c.name: (c.correct, c.denominator) for c in report.run.counts}


def outcome(report):
    return report.cases[0]


def test_perfect_saved_candidate_preserves_wrong_printed_total_and_null_usage():
    report = score(dataset(), (prediction(),), identity())
    assert report.scorer_version == SCORER_VERSION == "extract-scorer-v1"
    assert report.run.case_outcomes[0].exact_document_correct is True
    assert counts(report)["field"] == (12, 12)
    assert counts(report)["value"] == (11, 11)
    assert counts(report)["row_precision"] == counts(report)["row_recall"] == (1, 1)
    assert report.real_adapter_successes == 0
    assert report.quality_gate == "not_assessed"
    assert report.evaluation_exit_code == 0  # Software report, no extraction-quality pass.
    assert report.run.case_outcomes[0].usage.input_tokens is None
    assert report.semantic_evidence_support is None


def test_wrong_schema_valid_value_is_a_scored_failure_not_execution_failure():
    report = score(dataset(), (prediction(doc=document(printed_total=field("24.00"))),), identity())
    assert report.run.case_outcomes[0].state == "succeeded"
    assert report.run.case_outcomes[0].exact_document_correct is False
    assert counts(report)["field/printed_total"] == (0, 1)
    assert counts(report)["status/printed_total"] == (1, 1)
    assert report.evaluation_exit_code == 0


@pytest.mark.parametrize("status", ["missing", "unreadable", "ambiguous"])
def test_filling_an_unresolved_expected_field_is_unsupported(status):
    expected = case(expected=document(printed_tax=field(status=status)))
    report = score(
        dataset(expected), (prediction(expected, document(printed_tax=field("0.00"))),), identity()
    )
    assert report.run.case_outcomes[0].unsupported_fills == 1
    assert counts(report)["value/printed_tax"] == (0, 1)
    assert counts(report)["field/printed_tax"] == (0, 1)


def test_missing_and_zero_and_unresolved_statuses_are_distinct():
    expected = case(expected=document(printed_tax=field("0.00")))
    report = score(dataset(expected), (prediction(expected, document()),), identity())
    assert counts(report)["field/printed_tax"] == (0, 1)
    assert report.run.case_outcomes[0].unsupported_fills == 0
    expected = case(expected=document(printed_tax=field(status="unreadable")))
    report = score(dataset(expected), (prediction(expected, document()),), identity())
    assert counts(report)["value/printed_tax"] == (0, 0)
    assert counts(report)["status/printed_tax"] == (0, 1)
    assert report.run.case_outcomes[0].exact_document_correct is False


def test_duplicate_descriptions_match_earliest_occurrence_never_correct_amount():
    expected = case(expected=document([row("Same", "10.00", 0), row("Same", "20.00", 1)]))
    predicted = document([row("Same", "20.00", 0), row("Same", "10.00", 1)])
    report = score(dataset(expected), (prediction(expected, predicted),), identity())
    assert [(r.expected_index, r.predicted_index) for r in outcome(report).rows] == [(0, 0), (1, 1)]
    assert counts(report)["row_alignment_recall"] == (2, 2)
    assert counts(report)["row_recall"] == (0, 2)
    assert counts(report)["field/unit_price"] == (0, 2)
    assert report.run.case_outcomes[0].exact_document_correct is False


def test_description_whitespace_only_is_normalized_and_order_gaps_do_not_matter():
    expected = case(expected=document([row("Work  done\nnow", order=7)]))
    predicted = document([row(" Work\tdone now ", order=12)])
    report = score(dataset(expected), (prediction(expected, predicted),), identity())
    assert counts(report)["row_recall"] == (1, 1)
    assert report.run.case_outcomes[0].exact_document_correct is True


@pytest.mark.parametrize("description", ["service", "Service!", "Other"])
def test_description_case_punctuation_and_meaning_are_not_normalized(description):
    report = score(dataset(), (prediction(doc=document([row(description)])),), identity())
    assert counts(report)["row_recall"] == (0, 1)
    assert counts(report)["row_precision"] == (0, 1)
    assert counts(report)["field/description"] == (0, 2)
    assert report.run.case_outcomes[0].unsupported_fills == 4


def test_missing_and_extra_rows_have_union_field_denominators():
    expected = case(expected=document([row("A", order=0), row("B", order=1)]))
    predicted = document([row("A", order=0), row("Extra", order=1)])
    report = score(dataset(expected), (prediction(expected, predicted),), identity())
    assert counts(report)["row_recall"] == (1, 2)
    assert counts(report)["row_precision"] == (1, 2)
    assert counts(report)["field"] == (12, 20)  # Eight headers plus three row slots.
    assert [(r.expected_index, r.predicted_index) for r in outcome(report).rows] == [
        (0, 0),
        (1, None),
        (None, 1),
    ]
    assert report.run.case_outcomes[0].unsupported_fills == 4


def test_reordered_unique_rows_match_for_diagnosis_but_fail_exact_document_order():
    expected = case(expected=document([row("A", order=0), row("B", order=1)]))
    report = score(
        dataset(expected),
        (prediction(expected, document([row("B", order=0), row("A", order=1)])),),
        identity(),
    )
    assert counts(report)["row_recall"] == (2, 2)
    assert not outcome(report).rows_in_source_order
    assert report.run.case_outcomes[0].exact_document_correct is False


@pytest.mark.parametrize(
    "state,exit_code", [("failed", 1), ("interrupted", 1), ("unsupported", 1), ("unavailable", 3)]
)
def test_all_failure_states_keep_field_row_and_document_denominators(state, exit_code):
    report = score(dataset(), (prediction(state=state),), identity())
    assert counts(report)["field"] == (0, 12)
    assert counts(report)["value"] == (0, 11)
    assert counts(report)["row_recall"] == (0, 1)
    assert counts(report)["exact_document"] == (0, 1)
    assert report.run.case_outcomes[0].error.code == "controlled_failure"
    assert report.evaluation_exit_code == exit_code


def test_empty_real_provider_results_never_form_a_quality_pass():
    report = score(dataset(case(1), case(2)), (), identity(mode="model"))
    assert len(report.cases) == 2
    assert {c.state for c in report.run.case_outcomes} == {"interrupted"}
    assert {c.error.code for c in report.run.case_outcomes} == {"prediction_missing"}
    assert counts(report)["exact_document"] == (0, 2)
    assert counts(report)["field"] == (0, 24)
    assert report.real_adapter_successes == 0 and report.quality_gate == "not_assessed"
    assert report.evaluation_exit_code == 1


def test_slices_keep_failures_simulated_and_real_records_distinct():
    a, b, c = case(1), case(2, family="example-b", source_kind="scanned"), case(3, smoke=False)
    report = score(
        dataset(a, b, c),
        (
            prediction(a, execution_kind="real_adapter"),
            prediction(b, state="unavailable", execution_kind="real_adapter"),
            prediction(c),
        ),
        identity(),
    )
    slices = {s.name: {m.name: (m.correct, m.denominator) for m in s.counts} for s in report.slices}
    assert slices["split/smoke"]["exact_document"] == (1, 2)
    assert slices["family/example-b"]["exact_document"] == (0, 1)
    assert slices["source/scanned"]["execution_success"] == (0, 1)
    assert slices["execution/real_adapter"]["exact_document"] == (1, 2)
    assert slices["execution/simulated"]["exact_document"] == (1, 1)
    assert report.real_adapter_successes == 1
    assert report.evaluation_exit_code == 3


def test_saved_json_and_report_round_trip_and_retain_trace_version_and_zero_usage():
    item = prediction(
        usage=Usage(input_tokens=0, output_tokens=0), duration=0.0, trace_artifact_ids=(uuid4(),)
    )
    saved = SavedPrediction.model_validate_json(item.model_dump_json())
    report = score(dataset(), (saved,), identity())
    copied = type(report).model_validate_json(report.model_dump_json())
    assert copied == report
    assert outcome(report).version_manifest == saved.version_manifest
    assert report.run.case_outcomes[0].trace_artifact_ids == item.trace_artifact_ids
    assert report.run.case_outcomes[0].duration == 0.0
    assert report.run.case_outcomes[0].usage.output_tokens == 0


def test_initial_membership_preserves_twelve_cases_and_fixed_ten_smoke_cases():
    cases = tuple(case(i, smoke=i <= 10) for i in range(1, 13))
    report = score(dataset(*cases), (), identity())
    assert len(report.cases) == 12
    assert next(s for s in report.slices if s.name == "split/smoke").case_count == 10
    assert [c.case_id for c in report.run.case_outcomes] == [c.case_id for c in cases]


@pytest.mark.parametrize(
    "change",
    [
        dict(source_sha256="f" * 64),
        dict(configuration_sha256="f" * 64),
        dict(code_identity="other"),
        dict(mode="model"),
    ],
)
def test_foreign_saved_prediction_identity_is_rejected(change):
    item = prediction()
    # model_copy bypass is caught when the service revalidates the input boundary.
    with pytest.raises(ValueError):
        score(dataset(), (item.model_copy(update=change),), identity())


def test_duplicate_unexpected_cases_and_dataset_mismatch_are_rejected():
    with pytest.raises(ValueError, match="duplicate_prediction"):
        score(dataset(), (prediction(), prediction()), identity())
    with pytest.raises(ValueError, match="unexpected_prediction"):
        score(dataset(), (prediction(case(2)),), identity())
    with pytest.raises(ValueError, match="dataset_identity_mismatch"):
        score(dataset(), (), identity(dataset_sha256="f" * 64))
    with pytest.raises(ValidationError):
        dataset(case(), case())


@pytest.mark.parametrize("change", [dict(scorer_version="v2"), dict(label_version="v2")])
def test_unknown_scorer_or_label_version_rejected(change):
    with pytest.raises(ValidationError):
        identity(**change)


@pytest.mark.parametrize(
    "value,status", [("0.00", "missing"), (None, "extracted"), ("", "extracted"), (None, "derived")]
)
def test_expected_values_cannot_hide_latent_unreadable_answers(value, status):
    with pytest.raises(ValidationError):
        field(value, status)


def test_rows_need_unique_increasing_source_order_and_no_hidden_row_ids():
    with pytest.raises(ValidationError):
        document([row(order=1), row(order=1)])
    with pytest.raises(ValidationError):
        ScoreRow.model_validate(row().model_dump() | {"row_id": "secret"})


def test_empty_rows_have_unknown_precision_and_recall_not_a_perfect_score():
    expected = case(expected=document([]))
    report = score(dataset(expected), (prediction(expected, document([])),), identity())
    assert counts(report)["row_recall"] == (0, 0)
    assert outcome(report).ratio("row_recall") is None
    assert outcome(report).ratio("exact_document") == 1.0


def test_whitespace_in_vendor_is_not_silently_normalized_by_the_scorer():
    report = score(
        dataset(), (prediction(doc=document(vendor_name=field("Example  Ltd"))),), identity()
    )
    assert counts(report)["field/vendor_name"] == (0, 1)


def test_simulated_mode_cannot_claim_real_adapter_execution():
    with pytest.raises(ValidationError):
        prediction(mode="simulated", execution_kind="real_adapter")


def test_empty_real_slice_has_zero_denominators_and_no_inferred_quality():
    report = score(dataset(), (prediction(),), identity())
    empty = next(s for s in report.slices if s.name == "execution/real_adapter")
    assert empty.case_count == 0
    assert {c.name: (c.correct, c.denominator) for c in empty.counts}["exact_document"] == (0, 0)
    assert empty.unsupported_fills == 0


def test_slice_cross_products_keep_simulated_native_results_out_of_real_native_counts():
    a, b = case(1), case(2)
    report = score(
        dataset(a, b),
        (
            prediction(a),
            prediction(b, execution_kind="real_adapter", state="failed"),
        ),
        identity(),
    )
    real = next(s for s in report.slices if s.name == "execution/real_adapter/source/native")
    assert {c.name: (c.correct, c.denominator) for c in real.counts}["exact_document"] == (0, 1)


def test_report_binds_prediction_content_and_preserves_extraction_link():
    from hashlib import sha256

    item = prediction()
    report = score(dataset(), (item,), identity())
    canonical = json.dumps(
        item.model_dump(mode="json"),
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode()
    assert outcome(report).saved_prediction_sha256 == sha256(canonical).hexdigest()
    assert outcome(report).extraction_id == item.candidate.extraction_id
    changed = prediction(doc=document(printed_tax=field("0.00")))
    assert (
        outcome(score(dataset(), (changed,), identity())).saved_prediction_sha256
        != outcome(report).saved_prediction_sha256
    )
    assert score(dataset(), (changed,), identity()).unsupported_fills == 1


@pytest.mark.parametrize(
    "change",
    [
        dict(document_id=uuid4()),
        dict(attempt_id=uuid4()),
        dict(candidate=None),
        dict(state="failed"),
        dict(
            version_manifest=VersionManifest(
                pipeline_id="f" * 64,
                identities=(dict(component="schema", version="extract-v1", content_sha256=None),),
            )
        ),
    ],
)
def test_saved_prediction_cannot_claim_success_with_inconsistent_candidate_provenance(change):
    item = prediction()
    with pytest.raises(ValidationError):
        SavedPrediction.model_validate(item.model_dump() | change)


def test_nested_model_copy_cannot_bypass_observable_label_or_candidate_validation():
    expected = case()
    bad_field = field().model_copy(update={"value": "hidden answer"})
    bad_doc = expected.expected.model_copy(update={"printed_tax": bad_field})
    bad_case = expected.model_copy(update={"expected": bad_doc})
    bad_data = dataset().model_copy(update={"cases": (bad_case,)})
    with pytest.raises(ValidationError):
        score(bad_data, (), identity())
    saved = prediction()
    foreign = saved.candidate.model_copy(update={"attempt_id": uuid4()})
    with pytest.raises(ValidationError):
        score(dataset(), (saved.model_copy(update={"candidate": foreign}),), identity())


def test_all_extra_rows_and_all_missing_rows_are_counted_without_cross_field_null_credit():
    expected = case(expected=document([]))
    extra = score(dataset(expected), (prediction(expected, document([row()])),), identity())
    assert counts(extra)["field"] == (8, 12)
    assert counts(extra)["row_precision"] == (0, 1)
    assert counts(extra)["row_recall"] == (0, 0)
    missing = score(dataset(), (prediction(doc=document([])),), identity())
    assert counts(missing)["field"] == (8, 12)
    assert counts(missing)["row_precision"] == (0, 0)
    assert counts(missing)["row_recall"] == (0, 1)


def test_unresolved_row_descriptions_cannot_match_by_latent_position_or_amount():
    unresolved = row().model_dump() | {"description": field(status="unreadable")}
    expected = case(expected=document([ScoreRow.model_validate(unresolved)]))
    report = score(dataset(expected), (prediction(expected),), identity())
    assert counts(report)["row_alignment_recall"] == (0, 1)
    assert report.run.case_outcomes[0].exact_document_correct is False
