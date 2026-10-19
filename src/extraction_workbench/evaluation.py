"""Frozen v1 scoring of saved records, with no extraction, label I/O or quality gate.

Callers separately verify dataset/label hashes and supply observable expectations. A saved
candidate's evidence is structurally validated; semantic support is never inferred here.
"""

import hashlib
import json
from collections import defaultdict, deque
from typing import Annotated, Final, Literal, Self
from uuid import UUID

from pydantic import Field, model_validator

from extraction_workbench.contracts import (
    MAX_DOCUMENT_ROWS,
    CandidateExtraction,
    EvaluationCase,
    EvaluationCount,
    EvaluationRun,
    Failure,
    NonemptyText,
    NonnegativeInt,
    NonnegativeNumber,
    Sha256,
    StrictRecord,
    Usage,
    VersionManifest,
)

SCORER_VERSION: Final = "extract-scorer-v1"
LABEL_VERSION: Final = "observable-labels-v1"
Status = Literal["extracted", "missing", "unreadable", "ambiguous"]
Mode = Literal["rules", "model", "simulated"]
ExecutionKind = Literal["real_adapter", "simulated"]
State = Literal["succeeded", "failed", "interrupted", "unavailable", "unsupported"]
SourceKind = Literal["native", "scanned", "mixed"]
HEADER_ROLES: Final = (
    "document_type",
    "vendor_name",
    "document_number",
    "document_date",
    "currency",
    "printed_subtotal",
    "printed_tax",
    "printed_total",
)
ROW_ROLES: Final = ("description", "quantity", "unit_price", "printed_line_total")


class ScoringError(ValueError):
    """Safe boundary/identity failure, never a silently omitted case."""


class ScoreField(StrictRecord):
    """Value/status projection only; null is never a hidden unreadable answer."""

    value: NonemptyText | None
    status: Status

    @model_validator(mode="after")
    def observable_value(self) -> Self:
        if (self.status == "extracted") != (self.value is not None):
            raise ValueError("only extracted fields have a non-null value")
        return self


class ScoreRow(StrictRecord):
    source_order: NonnegativeInt
    description: ScoreField
    quantity: ScoreField
    unit_price: ScoreField
    printed_line_total: ScoreField

    def scoring_fields(self) -> tuple[ScoreField, ...]:
        return (self.description, self.quantity, self.unit_price, self.printed_line_total)


class ScoreDocument(StrictRecord):
    """Independent observable expectations; never manufactured by the normalizer."""

    document_type: Literal["invoice", "quotation"]
    vendor_name: ScoreField
    document_number: ScoreField
    document_date: ScoreField
    currency: ScoreField
    printed_subtotal: ScoreField
    printed_tax: ScoreField
    printed_total: ScoreField
    line_items: Annotated[tuple[ScoreRow, ...], Field(max_length=MAX_DOCUMENT_ROWS)]

    @model_validator(mode="after")
    def ordered_rows(self) -> Self:
        orders = [row.source_order for row in self.line_items]
        if orders != sorted(set(orders)):
            raise ValueError("rows need unique increasing source order")
        return self

    def scoring_fields(self) -> tuple[ScoreField, ...]:
        return (
            ScoreField(value=self.document_type, status="extracted"),
            self.vendor_name,
            self.document_number,
            self.document_date,
            self.currency,
            self.printed_subtotal,
            self.printed_tax,
            self.printed_total,
        )


class ExpectedCase(StrictRecord):
    case_id: NonemptyText
    source_sha256: Sha256
    family: NonemptyText
    source_kind: SourceKind
    smoke: bool
    label_version: Literal["observable-labels-v1"]
    label_sha256: Sha256
    expected: ScoreDocument


class ScoreDataset(StrictRecord):
    dataset_sha256: Sha256
    cases: Annotated[tuple[ExpectedCase, ...], Field(min_length=1)]

    @model_validator(mode="after")
    def unique_cases(self) -> Self:
        ids = [case.case_id for case in self.cases]
        sources = [case.source_sha256 for case in self.cases]
        if len(set(ids)) != len(ids) or len(set(sources)) != len(sources):
            raise ValueError("dataset needs unique case and source identities")
        return self


class ScoreIdentity(StrictRecord):
    run_id: UUID
    dataset_sha256: Sha256
    configuration_sha256: Sha256
    code_identity: NonemptyText
    mode: Mode
    report_artifact_id: UUID
    scorer_version: Literal["extract-scorer-v1"]
    label_version: Literal["observable-labels-v1"]


class SavedPrediction(StrictRecord):
    """Serialized terminal outcome, including failure and observable provenance."""

    case_id: NonemptyText
    source_sha256: Sha256
    configuration_sha256: Sha256
    code_identity: NonemptyText
    mode: Mode
    execution_kind: ExecutionKind
    document_id: UUID | None
    attempt_id: UUID | None
    state: State
    candidate: CandidateExtraction | None
    error: Failure | None
    duration: NonnegativeNumber | None
    usage: Usage
    trace_artifact_ids: tuple[UUID, ...]
    version_manifest: VersionManifest

    @model_validator(mode="after")
    def terminal_consistency(self) -> Self:
        if self.mode == "simulated" and self.execution_kind != "simulated":
            raise ValueError("simulated mode cannot claim real execution")
        if self.state == "succeeded":
            if self.candidate is None or self.error is not None:
                raise ValueError("success needs a complete candidate without technical error")
            if (self.document_id, self.attempt_id) != (
                self.candidate.document_id,
                self.candidate.attempt_id,
            ):
                raise ValueError("candidate identity mismatch")
            if self.version_manifest.pipeline_id != self.candidate.pipeline_id:
                raise ValueError("candidate pipeline mismatch")
            if any(
                ref.document_sha256 != self.source_sha256 for ref in self.candidate.all_evidence()
            ):
                raise ValueError("candidate source mismatch")
        elif self.candidate is not None or self.error is None:
            raise ValueError("unsuccessful outcome needs an error and no complete candidate")
        if self.error is not None:
            if self.error.document_id is not None and self.error.document_id != self.document_id:
                raise ValueError("error document mismatch")
            if self.error.attempt_id is not None and self.error.attempt_id != self.attempt_id:
                raise ValueError("error attempt mismatch")
        return self


class FieldOutcome(StrictRecord):
    role: NonemptyText
    expected_path: NonemptyText | None
    predicted_path: NonemptyText | None
    expected_status: Status | None
    predicted_status: Status | None
    value_correct: bool | None
    status_correct: bool
    correct: bool
    unsupported_fill: bool


class RowOutcome(StrictRecord):
    expected_index: NonnegativeInt | None
    predicted_index: NonnegativeInt | None
    expected_order: NonnegativeInt | None
    predicted_order: NonnegativeInt | None
    correct: bool


class CaseScore(StrictRecord):
    case_id: NonemptyText
    family: NonemptyText
    source_kind: SourceKind
    smoke: bool
    label_sha256: Sha256
    saved_prediction_sha256: Sha256 | None
    extraction_id: UUID | None
    execution_kind: ExecutionKind | None
    version_manifest: VersionManifest | None
    result: EvaluationCase
    fields: tuple[FieldOutcome, ...]
    rows: tuple[RowOutcome, ...]
    rows_in_source_order: bool

    def ratio(self, name: str) -> float | None:
        metric = next(c for c in self.result.field_status_row_outcomes if c.name == name)
        if metric.correct is None or not metric.denominator:
            return None
        return metric.correct / metric.denominator


class ScoreSlice(StrictRecord):
    name: NonemptyText
    case_count: NonnegativeInt
    unsupported_fills: NonnegativeInt
    counts: tuple[EvaluationCount, ...]


class ScoreReport(StrictRecord):
    scorer_version: Literal["extract-scorer-v1"]
    label_version: Literal["observable-labels-v1"]
    run: EvaluationRun
    cases: tuple[CaseScore, ...]
    slices: tuple[ScoreSlice, ...]
    real_adapter_successes: NonnegativeInt
    unsupported_fills: NonnegativeInt
    quality_gate: Literal["not_assessed"]
    semantic_evidence_support: None
    evaluation_exit_code: Literal[0, 1, 3]


def _project(candidate: CandidateExtraction) -> ScoreDocument:
    def item(value: str | None, status: str) -> ScoreField:
        return ScoreField.model_validate({"value": value, "status": status})

    return ScoreDocument(
        document_type=candidate.document_type,
        **{
            role: item(getattr(candidate, role).value, getattr(candidate, role).status)
            for role in HEADER_ROLES[1:]
        },
        line_items=tuple(
            ScoreRow(
                source_order=row.source_order,
                description=item(row.description.value, row.description.status),
                quantity=item(row.quantity.value, row.quantity.status),
                unit_price=item(row.unit_price.value, row.unit_price.status),
                printed_line_total=item(
                    row.printed_line_total.value, row.printed_line_total.status
                ),
            )
            for row in candidate.line_items
        ),
    )


def _description(row: ScoreRow) -> str | None:
    return " ".join(row.description.value.split()) if row.description.value is not None else None


def _match_rows(
    expected: tuple[ScoreRow, ...],
    predicted: tuple[ScoreRow, ...],
) -> tuple[tuple[int | None, int | None], ...]:
    # Description queues contain prediction positions only, never amounts/fixture row IDs.
    available: dict[str, deque[int]] = defaultdict(deque)
    for index, row in enumerate(predicted):
        key = _description(row)
        if key is not None:
            available[key].append(index)
    pairs: list[tuple[int | None, int | None]] = []
    used = set()
    for index, row in enumerate(expected):
        key = _description(row)
        match = available[key].popleft() if key is not None and available[key] else None
        pairs.append((index, match))
        if match is not None:
            used.add(match)
    pairs.extend((None, index) for index in range(len(predicted)) if index not in used)
    return tuple(pairs)


def _field(
    role: str,
    expected: ScoreField | None,
    predicted: ScoreField | None,
    expected_path: str | None,
    predicted_path: str | None,
) -> FieldOutcome:
    status_correct = (
        expected is not None and predicted is not None and expected.status == predicted.status
    )
    value_eligible = (expected is not None and expected.value is not None) or (
        predicted is not None and predicted.value is not None
    )
    value_correct = None
    if value_eligible:
        value_correct = (
            expected is not None
            and predicted is not None
            and expected.value is not None
            and expected.value == predicted.value
        )
        if role == "description" and expected is not None and predicted is not None:
            value_correct = (
                expected.value is not None
                and predicted.value is not None
                and (" ".join(expected.value.split()) == " ".join(predicted.value.split()))
            )
    return FieldOutcome(
        role=role,
        expected_path=expected_path,
        predicted_path=predicted_path,
        expected_status=expected.status if expected is not None else None,
        predicted_status=predicted.status if predicted is not None else None,
        value_correct=value_correct,
        status_correct=status_correct,
        correct=status_correct and (value_correct is not False),
        unsupported_fill=(
            predicted is not None
            and predicted.value is not None
            and (expected is None or expected.value is None)
        ),
    )


def _metrics(
    fields: tuple[FieldOutcome, ...],
    rows: tuple[RowOutcome, ...],
    state: State,
    exact: bool,
) -> tuple[EvaluationCount, ...]:
    counts: dict[str, list[int]] = {}

    def add(name: str, correct: int, denominator: int) -> None:
        pair = counts.setdefault(name, [0, 0])
        pair[0] += correct
        pair[1] += denominator

    for role in (None, *HEADER_ROLES, *ROW_ROLES):
        suffix = f"/{role}" if role else ""
        selected = fields if role is None else tuple(f for f in fields if f.role == role)
        add("field" + suffix, sum(f.correct for f in selected), len(selected))
        add("status" + suffix, sum(f.status_correct for f in selected), len(selected))
        eligible = tuple(f for f in selected if f.value_correct is not None)
        add("value" + suffix, sum(f.value_correct is True for f in eligible), len(eligible))
    for status in ("extracted", "missing", "unreadable", "ambiguous", "unmatched"):
        selected = tuple(f for f in fields if (f.expected_status or "unmatched") == status)
        add(f"expected_status/{status}", sum(f.correct for f in selected), len(selected))
    expected_rows = sum(r.expected_index is not None for r in rows)
    predicted_rows = sum(r.predicted_index is not None for r in rows)
    matched = sum(r.expected_index is not None and r.predicted_index is not None for r in rows)
    correct_rows = sum(r.correct for r in rows)
    add("row_alignment_precision", matched, predicted_rows)
    add("row_alignment_recall", matched, expected_rows)
    add("row_precision", correct_rows, predicted_rows)
    add("row_recall", correct_rows, expected_rows)
    add("exact_document", int(exact), 1)
    add("execution_success", int(state == "succeeded"), 1)
    return tuple(EvaluationCount(name=k, correct=v[0], denominator=v[1]) for k, v in counts.items())


def _score_case(case: ExpectedCase, prediction: SavedPrediction | None) -> CaseScore:
    candidate = prediction.candidate if prediction is not None else None
    predicted = _project(candidate) if candidate is not None else None
    expected = case.expected
    fields = [
        _field(role, e, p, role, role if p is not None else None)
        for role, e, p in zip(
            HEADER_ROLES,
            expected.scoring_fields(),
            predicted.scoring_fields() if predicted is not None else (None,) * len(HEADER_ROLES),
            strict=True,
        )
    ]
    predicted_rows = predicted.line_items if predicted is not None else ()
    pairs = _match_rows(expected.line_items, predicted_rows)
    rows = []
    for ei, pi in pairs:
        e_row = expected.line_items[ei] if ei is not None else None
        p_row = predicted_rows[pi] if pi is not None else None
        row_fields = tuple(
            _field(
                role,
                e,
                p,
                f"line_items.{ei}.{role}" if ei is not None else None,
                f"line_items.{pi}.{role}" if pi is not None else None,
            )
            for role, e, p in zip(
                ROW_ROLES,
                e_row.scoring_fields() if e_row is not None else (None,) * 4,
                p_row.scoring_fields() if p_row is not None else (None,) * 4,
                strict=True,
            )
        )
        fields.extend(row_fields)
        rows.append(
            RowOutcome(
                expected_index=ei,
                predicted_index=pi,
                expected_order=e_row.source_order if e_row is not None else None,
                predicted_order=p_row.source_order if p_row is not None else None,
                correct=all(f.correct for f in row_fields),
            )
        )
    matched_order = [pi for ei, pi in pairs if ei is not None and pi is not None]
    ordered = matched_order == sorted(matched_order)
    state: State = prediction.state if prediction is not None else "interrupted"
    exact = state == "succeeded" and ordered and all(f.correct for f in fields)
    error = (
        prediction.error
        if prediction is not None
        else Failure(
            code="prediction_missing",
            message="No saved outcome for an intended case",
            stage="evaluation",
            document_id=None,
            attempt_id=None,
            page_number=None,
            unit_id=None,
            limit_name=None,
            configured_limit=None,
            observed_value=None,
            retryable=False,
        )
    )
    result = EvaluationCase(
        case_id=case.case_id,
        source_sha256=case.source_sha256,
        document_id=prediction.document_id if prediction is not None else None,
        attempt_id=prediction.attempt_id if prediction is not None else None,
        state=state,
        field_status_row_outcomes=_metrics(tuple(fields), tuple(rows), state, exact),
        unsupported_fills=sum(f.unsupported_fill for f in fields),
        exact_document_correct=exact,
        duration=prediction.duration if prediction is not None else None,
        usage=prediction.usage
        if prediction is not None
        else Usage(input_tokens=None, output_tokens=None),
        trace_artifact_ids=prediction.trace_artifact_ids if prediction is not None else (),
        error=error,
    )
    return CaseScore(
        case_id=case.case_id,
        family=case.family,
        source_kind=case.source_kind,
        smoke=case.smoke,
        label_sha256=case.label_sha256,
        saved_prediction_sha256=hashlib.sha256(
            json.dumps(
                prediction.model_dump(mode="json"),
                sort_keys=True,
                separators=(",", ":"),
                ensure_ascii=False,
                allow_nan=False,
            ).encode()
        ).hexdigest()
        if prediction is not None
        else None,
        extraction_id=candidate.extraction_id if candidate is not None else None,
        execution_kind=prediction.execution_kind if prediction is not None else None,
        version_manifest=prediction.version_manifest if prediction is not None else None,
        result=result,
        fields=tuple(fields),
        rows=tuple(rows),
        rows_in_source_order=ordered,
    )


def _aggregate(cases: tuple[CaseScore, ...]) -> tuple[EvaluationCount, ...]:
    # Even an empty slice exposes each metric with 0/0, never a fabricated perfect rate.
    counts = {m.name: [0, 0] for m in _metrics((), (), "interrupted", False)}
    for case in cases:
        for metric in case.result.field_status_row_outcomes:
            pair = counts.setdefault(metric.name, [0, 0])
            # All automatic v1 metrics are measured software comparisons, never semantic audits.
            assert metric.correct is not None
            pair[0] += metric.correct
            pair[1] += metric.denominator
    return tuple(EvaluationCount(name=k, correct=v[0], denominator=v[1]) for k, v in counts.items())


def score(
    dataset: ScoreDataset,
    predictions: tuple[SavedPrediction, ...],
    identity: ScoreIdentity,
) -> ScoreReport:
    """Score exactly the intended set; reject ambiguous joins instead of dropping records.

    Serialization uses model_validate_json/model_dump_json on these strict records. No file or
    provider access occurs. Hash verification/publication is the later caller's responsibility.
    """
    dataset = ScoreDataset.model_validate(dataset)
    identity = ScoreIdentity.model_validate(identity)
    if dataset.dataset_sha256 != identity.dataset_sha256:
        raise ScoringError("dataset_identity_mismatch")
    intended = {case.case_id: case for case in dataset.cases}
    saved: dict[str, SavedPrediction] = {}
    for raw in predictions:
        prediction = SavedPrediction.model_validate(raw)
        if prediction.case_id in saved:
            raise ScoringError("duplicate_prediction")
        if prediction.case_id not in intended:
            raise ScoringError("unexpected_prediction")
        if prediction.source_sha256 != intended[prediction.case_id].source_sha256:
            raise ScoringError("source_identity_mismatch")
        if (prediction.configuration_sha256, prediction.code_identity, prediction.mode) != (
            identity.configuration_sha256,
            identity.code_identity,
            identity.mode,
        ):
            raise ScoringError("prediction_run_identity_mismatch")
        saved[prediction.case_id] = prediction
    cases = tuple(_score_case(case, saved.get(case.case_id)) for case in dataset.cases)
    groups: dict[str, list[CaseScore]] = {
        "split/dev": [],
        "split/smoke": [],
        "execution/real_adapter": [],
        "execution/simulated": [],
        "execution/unknown": [],
        "source/native": [],
        "source/scanned": [],
        "source/mixed": [],
    }
    for case in cases:
        groups["split/dev"].append(case)
        if case.smoke:
            groups["split/smoke"].append(case)
        groups[f"execution/{case.execution_kind or 'unknown'}"].append(case)
        groups[f"source/{case.source_kind}"].append(case)
        groups.setdefault(f"family/{case.family}", []).append(case)
        execution = f"execution/{case.execution_kind or 'unknown'}"
        groups.setdefault(f"{execution}/source/{case.source_kind}", []).append(case)
        groups.setdefault(f"{execution}/family/{case.family}", []).append(case)
    slices = tuple(
        ScoreSlice(
            name=name,
            case_count=len(group),
            unsupported_fills=sum(c.result.unsupported_fills for c in group),
            counts=_aggregate(tuple(group)),
        )
        for name, group in groups.items()
    )
    exit_code: Literal[0, 1, 3] = 0
    if any(case.result.state == "unavailable" for case in cases):
        exit_code = 3
    elif any(case.result.state != "succeeded" for case in cases):
        exit_code = 1
    return ScoreReport(
        scorer_version=SCORER_VERSION,
        label_version=LABEL_VERSION,
        run=EvaluationRun(
            run_id=identity.run_id,
            dataset_sha256=identity.dataset_sha256,
            configuration_sha256=identity.configuration_sha256,
            code_identity=identity.code_identity,
            mode=identity.mode,
            case_outcomes=tuple(case.result for case in cases),
            counts=_aggregate(cases),
            report_artifact_id=identity.report_artifact_id,
        ),
        cases=cases,
        slices=slices,
        real_adapter_successes=sum(
            case.execution_kind == "real_adapter" and case.result.state == "succeeded"
            for case in cases
        ),
        unsupported_fills=sum(case.result.unsupported_fills for case in cases),
        quality_gate="not_assessed",
        semantic_evidence_support=None,
        evaluation_exit_code=exit_code,
    )
