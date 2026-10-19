"""Safe linked observability. Detailed content stays in bounded, scoped local artifacts.

Version identities are declarations, not provider-readiness verdicts. Events/calls commit before
operational JSON is emitted; sink failure never removes committed evidence or triggers a retry.
"""

import hashlib
import json
import math
from collections.abc import Callable, Iterable
from time import monotonic
from typing import Literal
from uuid import UUID, uuid4

from sqlalchemy import text

from extraction_workbench.artifacts import ArtifactStore
from extraction_workbench.config import ResourceLimits
from extraction_workbench.contracts import (
    Artifact,
    Failure,
    MappingUnit,
    ModelCall,
    StageEvent,
    Usage,
    VersionIdentity,
    VersionManifest,
)
from extraction_workbench.storage import Journal

_COMPONENTS = frozenset(
    {
        "code",
        "lock",
        "configuration",
        "ocr",
        "provider",
        "model",
        "tokenizer",
        "prompt",
        "schema",
        "normalizer",
        "dataset",
    }
)
_BASE = frozenset({"code", "lock", "configuration", "schema", "normalizer"})
_MODEL = frozenset({"provider", "model", "tokenizer", "prompt"})
_STAGES = frozenset(
    {
        "attempt",
        "ingest",
        "observation",
        "render",
        "routing",
        "ocr",
        "mapping",
        "model",
        "normalization",
        "candidate",
        "artifacts",
        "storage",
        "inspection",
        "evaluation",
    }
)
_STATES = frozenset({"started", "succeeded", "failed", "interrupted", "unavailable"})
_FAILURES = frozenset(
    {
        "unsupported_media",
        "corrupt_document",
        "encrypted_document",
        "upload_too_large",
        "page_limit_exceeded",
        "pixel_limit_exceeded",
        "stage_timeout",
        "context_budget_exceeded",
        "response_limit_exceeded",
        "multiple_documents",
        "unclassifiable_document",
        "provider_unavailable",
        "invalid_geometry",
        "no_usable_text",
        "model_incompatible",
        "invalid_model_output",
        "invalid_evidence",
        "output_truncated",
        "processing_busy",
        "attempt_interrupted",
        "artifact_write_failed",
        "artifact_hash_mismatch",
        "journal_write_failed",
        "stage_failed",
    }
)
_FINISH = frozenset({"stop", "length", "timeout", "error", "cancelled", "unknown"})
ArtifactKind = Literal[
    "model_request",
    "model_response",
    "trace_diagnostic",
    "version_manifest",
    "page_observation",
]
_KINDS = frozenset(
    {
        "model_request",
        "model_response",
        "trace_diagnostic",
        "version_manifest",
        "page_observation",
    }
)


class TraceError(ValueError):
    """Fixed safe diagnostics; never pass raw exception strings or private records here."""


def _finite(value: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise TraceError("invalid_trace_clock")
    return float(value)


def build_manifest(
    identities: tuple[VersionIdentity, ...],
    *,
    mode: Literal["rules", "model"] = "rules",
    use_ocr: bool = False,
    evaluation: bool = False,
) -> VersionManifest:
    """Canonical declared identities; applicability is explicit, with no OS/provider probing.

    Callers obtain real code/lock/configuration/asset identities separately. Supplying a tag/hash
    does not verify actual bytes, token-count agreement, schema compatibility or readiness.
    """
    if mode not in {"rules", "model"} or type(use_ocr) is not bool or type(evaluation) is not bool:
        raise TraceError("invalid_version_manifest")
    try:
        checked = tuple(VersionIdentity.model_validate(value) for value in identities)
        names = {value.component for value in checked}
        required = _BASE | (_MODEL if mode == "model" else set())
        required |= {"ocr"} if use_ocr else set()
        required |= {"dataset"} if evaluation else set()
        if len(names) != len(checked) or not names <= _COMPONENTS or not required <= names:
            raise TraceError("invalid_version_manifest")
        hashed = {"configuration", "lock"} | (
            {"model", "tokenizer", "prompt", "schema"} if mode == "model" else set()
        )
        if any(value.content_sha256 is None for value in checked if value.component in hashed):
            raise TraceError("invalid_version_manifest")
        ordered = tuple(
            sorted(
                checked
                + (
                    VersionIdentity(
                        component="manifest",
                        version="extract-trace-manifest-v1",
                        content_sha256=None,
                    ),
                ),
                key=lambda value: value.component,
            )
        )
        payload = json.dumps(
            [value.model_dump(mode="json") for value in ordered],
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")
        return VersionManifest(pipeline_id=hashlib.sha256(payload).hexdigest(), identities=ordered)
    except (ValueError, TypeError):
        raise TraceError("invalid_version_manifest") from None


def safe_event_json(event: StageEvent, *, usage: Usage | None = None) -> str:
    """Only explicitly allowlisted metadata, even if given a record with unsafe free text."""
    try:
        event = StageEvent.model_validate(event)
        artifacts = []
        for detail in event.details:
            if detail.startswith("artifact:"):
                try:
                    artifacts.append(str(UUID(detail.removeprefix("artifact:"))))
                except ValueError:
                    pass
        return json.dumps(
            {
                "event_id": str(event.event_id),
                "sequence": event.sequence,
                "attempt_id": str(event.attempt_id),
                "page_number": event.page_number,
                "unit_id": str(event.unit_id) if event.unit_id else None,
                "call_id": str(event.call_id) if event.call_id else None,
                "stage": event.stage if event.stage in _STAGES else "unknown",
                "state": event.state if event.state in _STATES else "unknown",
                "elapsed_seconds": event.elapsed_seconds,
                "artifact_ids": artifacts,
                "error_code": (
                    event.error.code if event.error.code in _FAILURES else "stage_failed"
                )
                if event.error
                else None,
                "usage": Usage.model_validate(usage).model_dump(mode="json")
                if usage is not None
                else None,
            },
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        )
    except (ValueError, TypeError):
        raise TraceError("invalid_trace_event") from None


class TraceRecorder:
    """One trusted attempt/clock origin. No implicit recovery or concurrent-writer retry.

    Existing events require the original monotonic origin to continue timing; never infer elapsed
    downtime from wall-clock dates or reset a persisted timeline. The later supervisor owns scope.
    """

    def __init__(
        self,
        journal: Journal,
        files: ArtifactStore,
        attempt_id: UUID,
        *,
        clock: Callable[[], float] = monotonic,
        origin: float | None = None,
        log: Callable[[str], None] | None = None,
    ) -> None:
        attempt = journal.get_attempt(attempt_id)
        if attempt is None:
            raise TraceError("invalid_trace_scope")
        existing = journal.events(attempt_id)
        if existing and origin is None:
            raise TraceError("trace_origin_required")
        self.journal, self.files, self.attempt = journal, files, attempt
        self.clock, self.log = clock, log
        self.origin = _finite(clock() if origin is None else origin)

    def mark(self) -> float:
        return _finite(self.clock())

    def _scope(
        self, page_number: int | None, unit_id: UUID | None, call_id: UUID | None
    ) -> MappingUnit | None:
        if call_id is not None and unit_id is None:
            raise TraceError("invalid_trace_scope")
        try:
            with self.journal.engine.connect() as connection:
                mapping = None
                if page_number is not None:
                    exists = connection.execute(
                        text(
                            "SELECT 1 FROM page_observations WHERE attempt_id=:attempt "
                            "AND page_number=:value"
                        ),
                        {
                            "attempt": str(self.attempt.attempt_id),
                            "value": page_number,
                        },
                    ).scalar_one_or_none()
                    if exists is None:
                        raise TraceError("invalid_trace_scope")
                if unit_id is not None:
                    payload: str | None = connection.execute(
                        text(
                            "SELECT record FROM mapping_units WHERE attempt_id=:attempt "
                            "AND unit_id=:unit"
                        ),
                        {"attempt": str(self.attempt.attempt_id), "unit": str(unit_id)},
                    ).scalar_one_or_none()
                    if payload is None:
                        raise TraceError("invalid_trace_scope")
                    mapping = MappingUnit.model_validate_json(payload)
                    if page_number is not None and page_number not in mapping.page_numbers:
                        raise TraceError("invalid_trace_scope")
                if call_id is not None:
                    exists = connection.execute(
                        text(
                            "SELECT 1 FROM model_calls WHERE attempt_id=:attempt "
                            "AND unit_id=:unit AND call_id=:call"
                        ),
                        {
                            "attempt": str(self.attempt.attempt_id),
                            "unit": str(unit_id),
                            "call": str(call_id),
                        },
                    ).scalar_one_or_none()
                    if exists is None:
                        raise TraceError("invalid_trace_scope")
                return mapping
        except Exception:
            raise TraceError("invalid_trace_scope") from None

    def _failure(
        self, error: Failure, stage: str, page_number: int | None, unit_id: UUID | None
    ) -> Failure:
        try:
            error = Failure.model_validate(error)
        except ValueError:
            raise TraceError("invalid_trace_event") from None
        if error.attempt_id not in {None, self.attempt.attempt_id} or error.document_id not in {
            None,
            self.attempt.document_id,
        }:
            raise TraceError("invalid_trace_scope")
        if error.page_number not in {None, page_number} or error.unit_id not in {None, unit_id}:
            raise TraceError("invalid_trace_scope")
        known_limit = (
            error.limit_name in ResourceLimits.model_fields and error.limit_name != "version"
        )
        return Failure(
            code=error.code if error.code in _FAILURES else "stage_failed",
            message="Stage failed; inspect linked artifacts.",
            stage=stage,
            document_id=self.attempt.document_id,
            attempt_id=self.attempt.attempt_id,
            page_number=page_number,
            unit_id=unit_id,
            limit_name=error.limit_name if known_limit else None,
            configured_limit=error.configured_limit if known_limit else None,
            observed_value=error.observed_value if known_limit else None,
            retryable=error.retryable,
        )

    def emit(
        self,
        stage: str,
        state: str,
        *,
        page_number: int | None = None,
        unit_id: UUID | None = None,
        call_id: UUID | None = None,
        error: Failure | None = None,
        artifact_ids: tuple[UUID, ...] = (),
        usage: Usage | None = None,
    ) -> StageEvent:
        if stage not in _STAGES or state not in _STATES:
            raise TraceError("invalid_trace_event")
        if (state in {"failed", "interrupted", "unavailable"}) != (error is not None):
            raise TraceError("invalid_trace_event")
        self._scope(page_number, unit_id, call_id)
        for identity in artifact_ids:
            if self.journal.artifact_for_attempt(self.attempt.attempt_id, identity) is None:
                raise TraceError("invalid_trace_scope")
        previous = self.journal.events(self.attempt.attempt_id)
        elapsed = _finite(self.mark() - self.origin)
        if elapsed < 0 or (previous and elapsed < previous[-1].elapsed_seconds):
            raise TraceError("invalid_trace_clock")
        try:
            event = StageEvent(
                event_id=uuid4(),
                sequence=previous[-1].sequence + 1 if previous else 0,
                attempt_id=self.attempt.attempt_id,
                page_number=page_number,
                unit_id=unit_id,
                call_id=call_id,
                stage=stage,
                state=state,
                elapsed_seconds=elapsed,
                error=self._failure(error, stage, page_number, unit_id) if error else None,
                details=tuple(f"artifact:{identity}" for identity in artifact_ids),
            )
            # Validate optional usage before any persistence, even when no log sink is configured.
            rendered = safe_event_json(event, usage=usage)
            self.journal.append_event(event)
        except TraceError:
            raise
        except Exception:
            raise TraceError("trace_event_failed") from None
        if self.log is not None:
            try:
                self.log(rendered)
            except Exception:
                raise TraceError("trace_sink_failed") from None
        return event

    def store_artifact(
        self, chunks: Iterable[bytes], *, kind: ArtifactKind, media_type: str, max_bytes: int
    ) -> Artifact:
        if kind not in _KINDS:
            raise TraceError("invalid_trace_artifact")
        current = self.journal.get_attempt(self.attempt.attempt_id)
        if current is None or current.state not in {"created", "running"}:
            raise TraceError("invalid_trace_scope")
        try:
            record = self.files.put(chunks, kind=kind, media_type=media_type, max_bytes=max_bytes)
            self.journal.register_artifact(
                record,
                self.attempt.attempt_id,
                verify=lambda artifact: self.files.read_bytes(
                    artifact.artifact_id, lookup=lambda identity: record, max_bytes=max_bytes
                ),
            )
            return record
        except Exception:
            raise TraceError("trace_artifact_failed") from None

    def read_artifact(self, artifact_id: UUID, *, max_bytes: int) -> bytes:
        record = self.journal.artifact_for_attempt(self.attempt.attempt_id, artifact_id)
        if record is None:
            raise TraceError("invalid_trace_scope")
        try:
            return self.files.read_bytes(
                artifact_id, lookup=lambda identity: record, max_bytes=max_bytes
            )
        except Exception:
            raise TraceError("trace_artifact_failed") from None

    def store_manifest(self, *, max_bytes: int) -> Artifact:
        return self.store_artifact(
            (self.attempt.version_manifest.model_dump_json().encode("utf-8"),),
            kind="version_manifest",
            media_type="application/json",
            max_bytes=max_bytes,
        )

    def record_call(
        self, call: ModelCall, *, started_at: float, page_number: int | None = None
    ) -> ModelCall:
        try:
            call = ModelCall.model_validate(call)
        except ValueError:
            raise TraceError("invalid_trace_call") from None
        mapping = self._scope(page_number, call.unit_id, None)
        if mapping is None or mapping.input_sha256 != call.unit_input_sha256:
            raise TraceError("trace_identity_mismatch")
        versions = {value.component: value for value in self.attempt.version_manifest.identities}
        if not (_BASE | _MODEL) <= versions.keys() or any(
            versions[name].content_sha256 != digest
            for name, digest in (
                ("model", call.model_sha256),
                ("prompt", call.prompt_sha256),
                ("schema", call.schema_sha256),
            )
        ):
            raise TraceError("trace_identity_mismatch")
        elapsed = _finite(self.mark() - _finite(started_at))
        if elapsed < 0 or started_at < self.origin:
            raise TraceError("invalid_trace_clock")
        cleaned = ModelCall.model_validate(
            {
                **call.model_dump(),
                "duration": elapsed,
                "finish_reason": call.finish_reason
                if call.finish_reason in _FINISH or call.finish_reason is None
                else "unknown",
                "error": self._failure(call.error, "model", page_number, call.unit_id)
                if call.error
                else None,
            }
        )
        try:
            self.journal.record_call(cleaned)
        except Exception:
            raise TraceError("trace_call_failed") from None
        artifacts = (cleaned.request_artifact_id,) + (
            (cleaned.response_artifact_id,) if cleaned.response_artifact_id else ()
        )
        self.emit(
            "model",
            "failed" if cleaned.error else "succeeded",
            page_number=page_number,
            unit_id=cleaned.unit_id,
            call_id=cleaned.call_id,
            error=cleaned.error,
            artifact_ids=artifacts,
            usage=cleaned.usage,
        )
        return cleaned
