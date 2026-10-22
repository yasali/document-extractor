"""Frozen v1 scoring of saved records, with no extraction, label I/O or quality gate.

Callers separately verify dataset/label hashes and supply observable expectations. A saved
candidate's evidence is structurally validated; semantic support is never inferred here.
"""

import hashlib
import json
import os
import re
from collections import defaultdict, deque
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import TYPE_CHECKING, Annotated, Any, Final, Literal, Self, cast
from uuid import UUID

from pydantic import Field, TypeAdapter, model_validator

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

if TYPE_CHECKING:
    from extraction_workbench.config import ProcessingProfile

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


# Explicit T034 reporting boundary. All frozen v1 definitions above remain unchanged.
_REPORT_VERSION: Final = "extract-retained-report-v1"
_VIEW_VERSION: Final = "extract-report-v1"
_REPORT_BYTES: Final = 50_000_000
_ReportJSON = dict[str, Any]


class ReportError(ValueError):
    """Fixed safe reporting code/exit; never includes input data or paths."""

    def __init__(self, code: str, exit_code: int = 1) -> None:
        self.code, self.exit_code = code, exit_code
        super().__init__(code)


def _report_encode(value: Any) -> bytes:
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    ).encode()


def _report_hash(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _report_member(root: Path, name: str) -> Path:
    part = PurePosixPath(name)
    if (
        not name
        or "\\" in name
        or part.is_absolute()
        or str(part) != name
        or any(x in {".", ".."} for x in part.parts)
    ):
        raise ReportError("invalid_report_member")
    path = root
    for item in part.parts:
        path = path / item
        if path.is_symlink():
            raise ReportError("invalid_report_member")
    return path


def _report_read(root: Path, name: str, hashes: _ReportJSON | None = None) -> bytes:
    with _report_member(root, name).open("rb") as stream:
        data = stream.read(_REPORT_BYTES + 1)
    if len(data) > _REPORT_BYTES:
        raise ReportError("report_input_too_large")
    if hashes is not None and (name not in hashes or _report_hash(data) != hashes[name]):
        raise ReportError("report_hash_mismatch")
    return data


def _report_object(data: bytes) -> _ReportJSON:
    value = json.loads(data)
    if not isinstance(value, dict):
        raise ReportError("invalid_report_pack")
    return cast(_ReportJSON, value)


def _report_write(root: Path, name: str, data: bytes) -> None:
    if len(data) > _REPORT_BYTES:
        raise ReportError("report_output_too_large")
    path = _report_member(root, name)
    with path.open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    path.chmod(0o400)


def _report_sync(root: Path) -> None:
    descriptor = os.open(root, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def _report_resources(cases: tuple[CaseScore, ...]) -> _ReportJSON:
    dimensions: dict[str, Sequence[float | int | None]] = {
        "duration_seconds": [c.result.duration for c in cases],
        "input_tokens": [c.result.usage.input_tokens for c in cases],
        "output_tokens": [c.result.usage.output_tokens for c in cases],
    }
    result: _ReportJSON = {}
    for name, values in dimensions.items():
        known = [v for v in values if v is not None]
        result[name] = dict(
            known_total=sum(known) if known else None,
            known_case_count=len(known),
            case_count=len(cases),
            unknown_case_ids=[c.case_id for c, v in zip(cases, values, strict=True) if v is None],
            complete=len(known) == len(cases) and bool(cases),
        )
    return result


def _report_view(report: ScoreReport, receipt: _ReportJSON) -> _ReportJSON:
    return dict(
        version=_VIEW_VERSION,
        run_id=str(report.run.run_id),
        report_artifact_id=str(report.run.report_artifact_id),
        split=receipt["split"],
        dataset_sha256=report.run.dataset_sha256,
        input_dataset_sha256=receipt["input_dataset_sha256"],
        configuration_sha256=report.run.configuration_sha256,
        code_identity=report.run.code_identity,
        mode=report.run.mode,
        scorer_version=report.scorer_version,
        label_version=report.label_version,
        cases=[c.model_dump(mode="json") for c in report.cases],
        counts=[c.model_dump(mode="json") for c in report.run.counts],
        slices=[s.model_dump(mode="json") for s in report.slices],
        resources=_report_resources(report.cases),
        unsupported_fills=report.unsupported_fills,
        real_adapter_execution_successes=report.real_adapter_successes,
        semantic_evidence_support=None,
        quality_gate="not_assessed",
        proposal_only=True,
        approval_available=False,
        expected_error_checks=receipt["expected_error_checks"],
    )


def _report_gate(report: ScoreReport, checks: list[_ReportJSON]) -> int:
    selected = {c["case_id"]: c for c in checks}
    cases = {c.case_id: c for c in report.cases}
    if len(selected) != len(checks) or not set(selected).issubset(cases):
        raise ReportError("invalid_report_error_policy")
    code = 0
    for case in report.cases:
        check = selected.get(case.case_id)
        if check is not None:
            matched = bool(
                case.result.state != "succeeded"
                and case.result.error is not None
                and case.result.error.code == check["expected_error"]
                and case.saved_prediction_sha256 is not None
            )
            if type(check["passed"]) is not bool or check["passed"] != matched:
                raise ReportError("invalid_report_error_policy")
            if matched:
                continue
        if case.result.state == "unavailable":
            code = 3
        elif check is not None or not case.result.exact_document_correct:
            code = max(code, 1)
    return code


@dataclass(frozen=True)
class _ReportPack:
    receipt: _ReportJSON
    report: ScoreReport
    view: _ReportJSON
    ready_sha256: str


def _load_report_pack(root: Path, *, allow_outer: bool = True) -> _ReportPack:
    """Validate report/provenance members only. Never open labels or expected-value datasets."""
    try:
        root = root.resolve()
        ready_bytes = _report_read(root, "READY.json")
        receipt = _report_object(ready_bytes)
        hashes = receipt["files"]
        if (
            not isinstance(hashes, dict)
            or not isinstance(receipt.get("expected_error_checks"), list)
            or any(not isinstance(c, dict) for c in receipt["expected_error_checks"])
        ):
            raise ReportError("invalid_report_pack")
        for name, value in hashes.items():
            _report_member(root, name)
            if not isinstance(value, str) or not re.fullmatch("[a-f0-9]{64}", value):
                raise ReportError("invalid_report_pack")
        if "version" in receipt and receipt["version"] != _REPORT_VERSION:
            raise ReportError("unsupported_report_version", 2)
        if receipt.get("version") == _REPORT_VERSION and not allow_outer:
            raise ReportError("invalid_report_pack")
        report_name = str(UUID(receipt["report_artifact_id"])) + ".json"
        raw = _report_read(root, report_name, hashes)
        data = _report_object(raw)
        if data.get("scorer_version") != SCORER_VERSION:
            raise ReportError("scorer_version", 2)
        if data.get("label_version") != LABEL_VERSION:
            raise ReportError("label_version", 2)
        report = ScoreReport.model_validate_json(raw)
        if (
            str(report.run.run_id) != receipt["run_id"]
            or str(report.run.report_artifact_id) != receipt["report_artifact_id"]
            or report.run.dataset_sha256 != receipt["dataset_sha256"]
            or type(receipt["case_count"]) is not int
            or not report.cases
            or len(report.cases) != receipt["case_count"]
            or report.run.case_outcomes != tuple(c.result for c in report.cases)
            or report.run.counts != _aggregate(report.cases)
            or len({c.case_id for c in report.cases}) != len(report.cases)
            or receipt["split"] not in {"dev", "smoke"}
            or receipt["scorer_exit_code"] != report.evaluation_exit_code
            or receipt["proposal_only"] is not True
            or receipt["approval_available"] is not False
            or receipt["quality_gate"] != "not_assessed"
        ):
            raise ReportError("invalid_report_identity")
        prefix = "score-v1/" if receipt.get("version") == _REPORT_VERSION else ""
        manifest = _report_object(_report_read(root, prefix + "input-manifest.json", hashes))
        if (
            manifest["version"] != "extract-saved-eval-v1"
            or not isinstance(manifest.get("expected_errors", {}), dict)
            or manifest["configuration_sha256"] != report.run.configuration_sha256
            or manifest["code_identity"] != report.run.code_identity
            or manifest["mode"] != report.run.mode
        ):
            raise ReportError("invalid_report_provenance")
        predictions = TypeAdapter(tuple[SavedPrediction, ...]).validate_json(
            _report_read(root, prefix + "predictions.json", hashes)
        )
        saved = {p.case_id: p for p in predictions}
        cases = {c.case_id: c for c in report.cases}
        if len(saved) != len(predictions) or not set(saved).issubset(cases):
            raise ReportError("invalid_report_provenance")
        for case in report.cases:
            prediction = saved.get(case.case_id)
            if prediction is None:
                if (
                    case.saved_prediction_sha256 is not None
                    or case.result.state != "interrupted"
                    or case.result.error is None
                    or case.result.error.code != "prediction_missing"
                    or case.execution_kind is not None
                    or case.version_manifest is not None
                    or case.result.document_id is not None
                    or case.result.attempt_id is not None
                    or case.extraction_id is not None
                    or case.result.duration is not None
                    or case.result.usage.input_tokens is not None
                    or case.result.usage.output_tokens is not None
                    or case.result.trace_artifact_ids
                ):
                    raise ReportError("invalid_report_provenance")
                continue
            if (
                case.saved_prediction_sha256
                != _report_hash(_report_encode(prediction.model_dump(mode="json")))
                or prediction.source_sha256 != case.result.source_sha256
                or prediction.configuration_sha256 != report.run.configuration_sha256
                or prediction.code_identity != report.run.code_identity
                or prediction.mode != report.run.mode
                or prediction.execution_kind != case.execution_kind
                or prediction.version_manifest != case.version_manifest
                or prediction.document_id != case.result.document_id
                or prediction.attempt_id != case.result.attempt_id
                or prediction.state != case.result.state
                or prediction.error != case.result.error
                or prediction.duration != case.result.duration
                or prediction.usage != case.result.usage
                or prediction.trace_artifact_ids != case.result.trace_artifact_ids
                or case.extraction_id
                != (prediction.candidate.extraction_id if prediction.candidate else None)
            ):
                raise ReportError("invalid_report_provenance")
        policy = {c["case_id"]: c["expected_error"] for c in receipt["expected_error_checks"]}
        if policy != {k: v for k, v in manifest.get("expected_errors", {}).items() if k in cases}:
            raise ReportError("invalid_report_error_policy")
        _report_gate(report, receipt["expected_error_checks"])
        view = _report_view(report, receipt)
        if receipt.get("version") == _REPORT_VERSION:
            base_ready = _report_read(root, "score-v1/READY.json", hashes)
            base = _load_report_pack(root / "score-v1", allow_outer=False)
            if (
                receipt.get("report_publication_complete") is not True
                or base.ready_sha256 != receipt["base_ready_sha256"]
                or _report_hash(base_ready) != base.ready_sha256
                or base.report != report
                or base.receipt["evaluation_exit_code"] != receipt["base_evaluation_exit_code"]
                or receipt["evaluation_exit_code"]
                != _report_gate(report, receipt["expected_error_checks"])
                or _report_read(root, "report-v1.json", hashes) != _report_encode(view)
            ):
                raise ReportError("invalid_report_identity")
        return _ReportPack(receipt, report, view, _report_hash(ready_bytes))
    except ReportError:
        raise
    except (OSError, ValueError, TypeError, KeyError):
        raise ReportError("invalid_report_pack") from None


def evaluate_retained(
    input_root: Path, output: Path, split: str, profile: "ProcessingProfile"
) -> tuple[_ReportJSON, int]:
    """Explicit evaluator-only wrapper; keep frozen scorer/base publication immutable."""
    from extraction_workbench.api import ServiceError, evaluate_saved

    try:
        output = output.resolve()
        output.mkdir(mode=0o700)  # no reused or partial roots
        base, _ = evaluate_saved(input_root, output / "score-v1", split, profile)
        pack = _load_report_pack(output / "score-v1")
        code = _report_gate(pack.report, base["expected_error_checks"])
        report_name = str(pack.report.run.report_artifact_id) + ".json"
        _report_write(
            output, report_name, _report_read(output / "score-v1", report_name, base["files"])
        )
        _report_write(output, "report-v1.json", _report_encode(pack.view))
        files = {f"score-v1/{name}": value for name, value in base["files"].items()}
        files["score-v1/READY.json"] = pack.ready_sha256
        for name in [report_name, "report-v1.json"]:
            files[name] = _report_hash(_report_read(output, name))
        receipt = {
            **base,
            "version": _REPORT_VERSION,
            "files": files,
            "base_ready_sha256": pack.ready_sha256,
            "base_evaluation_exit_code": base["evaluation_exit_code"],
            "evaluation_exit_code": code,
            "report_publication_complete": True,
            "reporting_identity": {
                "version": _VIEW_VERSION,
                "code_sha256": _report_hash(Path(__file__).read_bytes()),
            },
        }
        _report_sync(output)
        _report_write(output, "READY.json", _report_encode(receipt))
        _report_sync(output)
        return receipt, code
    except (ServiceError, ReportError):
        raise
    except Exception:
        raise ReportError("report_publication_failed") from None


def _report_difference(before: Any, after: Any) -> Any:
    return None if before is None or after is None else after - before


def _report_metric_deltas(
    before: tuple[EvaluationCount, ...], after: tuple[EvaluationCount, ...]
) -> list[_ReportJSON]:
    a = {x.name: x for x in before}
    b = {x.name: x for x in after}
    result = []
    for name in sorted(set(a) | set(b)):
        x = a.get(name, EvaluationCount(name=name, correct=0, denominator=0))
        y = b.get(name, EvaluationCount(name=name, correct=0, denominator=0))
        xr = x.correct / x.denominator if x.correct is not None and x.denominator else None
        yr = y.correct / y.denominator if y.correct is not None and y.denominator else None
        result.append(
            dict(
                name=name,
                baseline_correct=x.correct,
                candidate_correct=y.correct,
                baseline_denominator=x.denominator,
                candidate_denominator=y.denominator,
                delta_correct=_report_difference(x.correct, y.correct),
                delta_denominator=y.denominator - x.denominator,
                baseline_ratio=xr,
                candidate_ratio=yr,
                delta_ratio=_report_difference(xr, yr),
            )
        )
    return result


def _report_changed_items(
    before: list[_ReportJSON], after: list[_ReportJSON], keys: tuple[str, ...]
) -> list[_ReportJSON]:
    a = {_report_encode([x[k] for k in keys]): x for x in before}
    b = {_report_encode([x[k] for k in keys]): x for x in after}
    return [
        dict(baseline=a.get(k), candidate=b.get(k))
        for k in sorted(set(a) | set(b))
        if a.get(k) != b.get(k)
    ]


def compare_runs(
    baseline_root: Path, candidate_root: Path, baseline_id: UUID, candidate_id: UUID
) -> tuple[_ReportJSON, int]:
    """Read two explicit saved reports; no label reads, rescoring, providers or input writes."""
    result: _ReportJSON = dict(
        version="extract-comparison-v1",
        compatible=False,
        reasons=[],
        deltas=None,
        baseline_run_id=str(baseline_id),
        candidate_run_id=str(candidate_id),
        quality_gate="not_assessed",
        semantic_evidence_support=None,
        proposal_only=True,
        approval_available=False,
        validation_scope="report_and_provenance_members_without_label_lookup",
    )
    try:
        a = _load_report_pack(baseline_root)
        b = _load_report_pack(candidate_root)
    except ReportError as error:
        if error.exit_code == 2:
            result["reasons"] = [error.code]
            return result, 2
        raise
    reasons = []
    if str(a.report.run.run_id) != str(baseline_id):
        reasons.append("baseline_run_id")
    if str(b.report.run.run_id) != str(candidate_id):
        reasons.append("candidate_run_id")
    for key in ["dataset_sha256", "split", "scorer_version", "label_version"]:
        if a.view[key] != b.view[key]:
            reasons.append(key)

    def membership(pack: _ReportPack) -> list[tuple[Any, ...]]:
        return sorted(
            (c.case_id, c.result.source_sha256, c.label_sha256, c.family, c.source_kind, c.smoke)
            for c in pack.report.cases
        )

    if membership(a) != membership(b):
        reasons.append("case_membership")
    if {x.name for x in a.report.run.counts} != {x.name for x in b.report.run.counts}:
        reasons.append("metric_semantics")
    result.update(baseline_ready_sha256=a.ready_sha256, candidate_ready_sha256=b.ready_sha256)
    for key, pack in [("baseline_identity", a), ("candidate_identity", b)]:
        result[key] = {
            name: pack.view[name]
            for name in [
                "run_id",
                "report_artifact_id",
                "dataset_sha256",
                "configuration_sha256",
                "code_identity",
                "mode",
                "scorer_version",
                "label_version",
            ]
        }
    if reasons:
        result["reasons"] = reasons
        return result, 2
    changes: _ReportJSON = {
        key: dict(baseline=a.view[key], candidate=b.view[key])
        for key in ["configuration_sha256", "code_identity", "mode", "input_dataset_sha256"]
        if a.view[key] != b.view[key]
    }
    ac = {c.case_id: c for c in a.report.cases}
    bc = {c.case_id: c for c in b.report.cases}
    cases = []
    provenance = []
    for identity in sorted(ac):
        x, y = ac[identity], bc[identity]
        xd = x.model_dump(mode="json")
        yd = y.model_dump(mode="json")
        cases.append(
            dict(
                case_id=identity,
                baseline_state=x.result.state,
                candidate_state=y.result.state,
                baseline_exact_document=x.result.exact_document_correct,
                candidate_exact_document=y.result.exact_document_correct,
                field_changes=_report_changed_items(
                    xd["fields"], yd["fields"], ("role", "expected_path", "predicted_path")
                ),
                row_changes=_report_changed_items(
                    xd["rows"], yd["rows"], ("expected_index", "predicted_index")
                ),
            )
        )
        old = dict(
            execution_kind=x.execution_kind,
            version_manifest=xd["version_manifest"],
            document_id=str(x.result.document_id) if x.result.document_id else None,
            attempt_id=str(x.result.attempt_id) if x.result.attempt_id else None,
            trace_artifact_ids=[str(k) for k in x.result.trace_artifact_ids],
        )
        new = dict(
            execution_kind=y.execution_kind,
            version_manifest=yd["version_manifest"],
            document_id=str(y.result.document_id) if y.result.document_id else None,
            attempt_id=str(y.result.attempt_id) if y.result.attempt_id else None,
            trace_artifact_ids=[str(k) for k in y.result.trace_artifact_ids],
        )
        if old != new:
            provenance.append(dict(case_id=identity, baseline=old, candidate=new))
    if provenance:
        changes["provenance"] = provenance
    if a.receipt.get("reporting_identity") != b.receipt.get("reporting_identity"):
        changes["reporting_identity"] = dict(
            baseline=a.receipt.get("reporting_identity"),
            candidate=b.receipt.get("reporting_identity"),
        )

    def policy(p: _ReportPack) -> _ReportJSON:
        return {c["case_id"]: c["expected_error"] for c in p.receipt["expected_error_checks"]}

    if policy(a) != policy(b):
        changes["expected_error_policy"] = dict(baseline=policy(a), candidate=policy(b))
    resources = {}
    for key in a.view["resources"]:
        x, y = a.view["resources"][key], b.view["resources"][key]
        resources[key] = dict(
            baseline=x,
            candidate=y,
            delta_known_total=_report_difference(x["known_total"], y["known_total"])
            if x["complete"] and y["complete"]
            else None,
        )
    slices = []
    ass = {s.name: s for s in a.report.slices}
    bss = {s.name: s for s in b.report.slices}
    for name in sorted(set(ass) | set(bss)):
        aa, bb = ass.get(name), bss.get(name)
        slices.append(
            dict(
                name=name,
                baseline_case_count=aa.case_count if aa else 0,
                candidate_case_count=bb.case_count if bb else 0,
                counts=_report_metric_deltas(aa.counts if aa else (), bb.counts if bb else ()),
            )
        )
    result.update(
        compatible=True,
        changes=changes,
        deltas=dict(
            counts=_report_metric_deltas(a.report.run.counts, b.report.run.counts),
            cases=cases,
            slices=slices,
            resources=resources,
            unsupported_fills=b.report.unsupported_fills - a.report.unsupported_fills,
        ),
        attribution="Observed differences only; configuration and provenance may be confounded.",
    )
    return result, 0
