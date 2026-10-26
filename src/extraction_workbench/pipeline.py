"""Serial native rules execution, owned workers and existing transactional publication.

No schema creation, provider acquisition, public CLI/API, stage replay or artifact cleanup.
The operator supplies an already migrated journal and existing private artifact store.
"""

import base64
import hashlib
import json
import math
import sys
import time
from collections import Counter
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from importlib.metadata import version
from pathlib import Path
from threading import Event
from typing import Any, Literal, cast
from uuid import UUID, uuid4

from sqlalchemy import event, text

from extraction_workbench.adapters.ocr import (
    OCRError,
    OCRInput,
    OCRProbe,
    PreparedOCR,
    run_trials,
    select_trial,
    sha256,
)
from extraction_workbench.adapters.ollama import (
    GenerationResult,
    ModelError,
    ModelIdentity,
    ModelProbe,
    PreparedCall,
    ProbeSourceRevision,
    checked_response,
    verify_compatibility,
)
from extraction_workbench.artifacts import ArtifactError, ArtifactStore
from extraction_workbench.audit_gate import (
    AuditAuthorization,
    AuditGateError,
    audit_identity,
    verify_audit,
)
from extraction_workbench.config import DeclaredOCR, ProcessingProfile, canonical_sha256
from extraction_workbench.contracts import (
    SCHEMA_VERSION,
    Artifact,
    Attempt,
    Candidate,
    CandidateEnvelope,
    CandidateExtraction,
    Document,
    Failure,
    MappingUnit,
    ModelCall,
    PageObservation,
    PageOutcome,
    SourceObject,
    StrictRecord,
    Usage,
    VersionIdentity,
    VersionManifest,
)
from extraction_workbench.evidence import EvidenceResolver
from extraction_workbench.mapping import (
    AUDITED_RULES_VERSION,
    BOUNDARY_VERSION,
    LABEL_PAIR_VERSION,
    ROBUST_PAIR_VERSION,
    ROBUST_RULES_VERSION,
    RULES_VERSION,
    STACKED_OCR_RULES_VERSION,
    STACKED_RULES_VERSION,
    VERTICAL_PAIR_VERSION,
    BoundaryPolicy,
    MappedModelUnit,
    RulesMappingError,
    RulesMappingResult,
    check_document_boundary,
    declarations_sha256,
    freeze_mapping_units,
    merge_model_units,
)
from extraction_workbench.normalization import NORMALIZER_VERSION, NormalizationError
from extraction_workbench.provider_contracts import (
    QuotedResponse,
    UnitContractError,
    UnitDeclaration,
    anchor_quotes,
    encoded,
    prompt_template,
    sha,
)
from extraction_workbench.routing import (
    BoundOCRTrials,
    RoutingError,
    RoutingRecord,
    adapt_ocr,
    decide_native,
)
from extraction_workbench.storage import Journal, JournalError
from extraction_workbench.tracing import TraceRecorder, build_manifest
from extraction_workbench.worker import (
    AUDITED_WORKER_VERSION,
    STACKED_OCR_WORKER_VERSION,
    STACKED_WORKER_VERSION,
    WORKER_VERSION,
    AuditedRulesRequest,
    AuditedStackedRulesRequest,
    DocumentLLMRequest,
    ErrorReply,
    NativeReply,
    NativeRequest,
    OwnedWorker,
    OwnershipLock,
    Reply,
    Request,
    RulesReply,
    RulesRequest,
    StackedRulesRequest,
    WorkerError,
    WorkerReceipt,
)

PIPELINE_VERSION = "extract-native-pipeline-v1"
STACKED_PIPELINE_VERSION = "extract-stacked-native-pipeline-v1"
STACKED_OCR_PIPELINE_VERSION = "extract-audited-stacked-routed-pipeline-v1"
_ROLES = (
    "vendor_name",
    "document_number",
    "document_date",
    "currency",
    "description",
    "quantity",
    "unit_price",
    "printed_line_total",
    "printed_subtotal",
    "printed_tax",
    "printed_total",
)


class PipelineError(ValueError):
    def __init__(self, code: str, *, attempt_id: UUID | None = None) -> None:
        super().__init__(code)
        self.attempt_id = attempt_id


class PipelineRun(StrictRecord):
    attempt: Attempt
    candidate: CandidateExtraction | None
    observations: tuple[PageObservation, ...]
    workers: tuple[WorkerReceipt, ...]
    artifacts: tuple[Artifact, ...]


@dataclass(frozen=True)
class _PageContext:
    source: SourceObject
    attempt: Attempt
    profile: ProcessingProfile
    observed: PageObservation
    native: NativeReply
    bitmap: bytes
    deadline: float
    lock_fd: int
    cancelled: Event | None
    diagnostic: Callable[[bytes, str], Artifact]
    retain: Callable[[PageObservation], None]
    check: Callable[[], None]
    receipts: list[WorkerReceipt]


def _failure(
    code: str,
    stage: str,
    attempt: Attempt,
    *,
    page: int | None = None,
    limit_name: str | None = None,
    configured: float | int | None = None,
    observed: float | int | None = None,
) -> Failure:
    return Failure(
        code=code,
        message="Document processing failed; inspect its linked diagnostics.",
        stage=stage,
        document_id=attempt.document_id,
        attempt_id=attempt.attempt_id,
        page_number=page,
        unit_id=None,
        limit_name=limit_name,
        configured_limit=configured,
        observed_value=observed,
        retryable=False,
    )


def _manifest(
    profile: ProcessingProfile,
    root: Path,
    *,
    pipeline_version: str = PIPELINE_VERSION,
    audit: AuditAuthorization | None = None,
    stacked: bool = False,
    robust: bool = False,
) -> VersionManifest:
    if audit is not None:
        verify_audit(audit, profile)
        if (
            hashlib.sha256((root / "uv.lock").read_bytes()).hexdigest()
            != dict(audit.components)["uv.lock"]
        ):
            raise AuditGateError("audit_lock_mismatch")
    package = Path(__file__).resolve().parent
    code = hashlib.sha256()
    for path in sorted(package.rglob("*.py")):
        code.update(str(path.relative_to(package)).encode() + b"\0" + path.read_bytes() + b"\0")
    dependencies = {
        name: version(name)
        for name in ("pdfplumber", "pdfminer.six", "pypdfium2", "pillow", "pydantic", "sqlalchemy")
    }
    dependencies["python"] = sys.version.split()[0]
    identities: tuple[VersionIdentity, ...] = (
        VersionIdentity(
            component="code",
            version="/".join(
                (
                    pipeline_version,
                    STACKED_OCR_WORKER_VERSION
                    if stacked and audit is not None
                    else STACKED_WORKER_VERSION
                    if stacked
                    else AUDITED_WORKER_VERSION
                    if audit is not None
                    else WORKER_VERSION,
                    ROBUST_RULES_VERSION
                    if robust
                    else STACKED_OCR_RULES_VERSION
                    if stacked and audit is not None
                    else STACKED_RULES_VERSION
                    if stacked
                    else AUDITED_RULES_VERSION
                    if audit is not None
                    else RULES_VERSION,
                    ROBUST_PAIR_VERSION
                    if robust
                    else VERTICAL_PAIR_VERSION
                    if stacked
                    else BOUNDARY_VERSION,
                )
            ),
            content_sha256=code.hexdigest(),
        ),
        VersionIdentity(
            component="lock",
            version="uv.lock",
            content_sha256=hashlib.sha256((root / "uv.lock").read_bytes()).hexdigest(),
        ),
        VersionIdentity(
            component="configuration",
            version=profile.version,
            content_sha256=profile.configuration_sha256,
        ),
        VersionIdentity(
            component="schema",
            version=SCHEMA_VERSION,
            content_sha256=hashlib.sha256((package / "contracts.py").read_bytes()).hexdigest(),
        ),
        VersionIdentity(
            component="normalizer",
            version=NORMALIZER_VERSION,
            content_sha256=hashlib.sha256((package / "normalization.py").read_bytes()).hexdigest(),
        ),
        VersionIdentity(
            component="provider",
            version=json.dumps(dependencies, sort_keys=True),
            content_sha256=None,
        ),
    )
    if audit is not None:
        identities += (audit_identity(audit),)
    return build_manifest(identities, use_ocr=audit is not None)


@contextmanager
def _publication_guard(
    journal: Journal, deadline: float, maximum: float, cancelled: Event | None = None
) -> Iterator[None]:
    """Check before each statement and commit; cancelled/expired work cannot publish success."""
    stopped: WorkerError | None = None

    def guard(*args: object) -> None:
        nonlocal stopped
        if cancelled is not None and cancelled.is_set():
            stopped = WorkerError("attempt_interrupted")
        elif time.monotonic() >= deadline:
            stopped = WorkerError(
                "stage_timeout",
                limit_name="attempt_deadline_seconds",
                configured_limit=maximum,
                observed_value=maximum + max(0.0, time.monotonic() - deadline),
            )
        if stopped is not None:
            raise stopped

    event.listen(journal.engine, "before_cursor_execute", guard)
    event.listen(journal.engine, "commit", guard)
    try:
        yield
    except Exception:
        # The journal deliberately wraps transaction errors. Restore only this guard's own
        # observed stop after rollback, leaving unrelated storage failures untouched.
        if stopped is not None:
            raise stopped from None
        raise
    finally:
        event.remove(journal.engine, "before_cursor_execute", guard)
        event.remove(journal.engine, "commit", guard)


class NativePipeline:
    pipeline_version = PIPELINE_VERSION
    routed = False
    processing_mode: Literal["rules", "model"] = "rules"

    def __init__(
        self,
        journal: Journal,
        files: ArtifactStore,
        *,
        worker: OwnedWorker | None = None,
        project_root: Path | None = None,
    ) -> None:
        self.journal, self.files = journal, files
        self.worker = worker if worker is not None else OwnedWorker()
        self.project_root = project_root or Path(__file__).resolve().parents[2]
        database = journal.engine.url.database
        if database is None:
            raise PipelineError("invalid_pipeline_storage")
        try:
            path = Path(database).resolve(strict=True)
        except OSError:
            raise PipelineError("invalid_pipeline_storage") from None
        self.lock_path = path.with_name(path.name + ".processing.lock")

    def _interrupt_prior(self) -> None:
        # Ownership is already exclusive. Existing monotonic timelines are never reconstructed.
        with self.journal.engine.connect() as connection:
            records: tuple[str, ...] = tuple(
                connection.execute(
                    text("SELECT record FROM attempts WHERE state IN ('created','running')")
                ).scalars()
            )
        for raw in records:
            previous = Attempt.model_validate_json(raw)
            now = datetime.now(UTC)
            if previous.state == "created":
                previous = Attempt.model_validate(
                    {**previous.model_dump(), "state": "running", "started_at": now}
                )
                self.journal.update_attempt(previous)
            interrupted = Attempt.model_validate(
                {
                    **previous.model_dump(),
                    "state": "interrupted",
                    "finished_at": now,
                    "reason": _failure("attempt_interrupted", "attempt", previous),
                }
            )
            self.journal.update_attempt(interrupted)

    def process(
        self,
        document_id: UUID,
        profile: ProcessingProfile,
        *,
        retry_of_attempt_id: UUID | None = None,
        on_started: Callable[[Attempt], None] | None = None,
        cancelled: Event | None = None,
    ) -> PipelineRun:
        try:
            selected = ProcessingProfile.model_validate(profile)
            if selected.mode != self.processing_mode or not isinstance(document_id, UUID):
                raise ValueError
        except (ValueError, TypeError):
            raise PipelineError("invalid_pipeline_request") from None
        try:
            self._preflight(selected)
            with OwnershipLock(self.lock_path) as owner:
                self._interrupt_prior()
                document = self.journal.get_document(document_id)
                if document is None:
                    raise PipelineError("unknown_document")
                source = self.journal.get_source(document.source_sha256)
                if source is None:
                    raise PipelineError("invalid_pipeline_storage")
                if retry_of_attempt_id is not None:
                    prior = self.journal.get_attempt(retry_of_attempt_id)
                    if prior is None or prior.document_id != document_id:
                        raise PipelineError("invalid_retry")
                return self._process(
                    owner.descriptor,
                    source,
                    document,
                    selected,
                    retry_of_attempt_id,
                    on_started,
                    cancelled,
                )
        except WorkerError as error:
            raise PipelineError(str(error)) from None
        except PipelineError:
            raise
        except Exception:
            raise PipelineError("pipeline_start_failed") from None

    def _process(
        self,
        lock_fd: int,
        source: SourceObject,
        document: Document,
        profile: ProcessingProfile,
        retry_of: UUID | None,
        on_started: Callable[[Attempt], None] | None,
        cancelled: Event | None,
    ) -> PipelineRun:
        origin = time.monotonic()
        deadline = origin + profile.limits.attempt_deadline_seconds
        attempt = Attempt(
            attempt_id=uuid4(),
            document_id=document.document_id,
            retry_of_attempt_id=retry_of,
            profile_id=profile.profile_id,
            configuration_sha256=profile.configuration_sha256,
            version_manifest=self._version_manifest(profile),
            state="created",
            started_at=None,
            finished_at=None,
            reason=None,
        )
        try:
            self.journal.create_attempt(attempt)
            attempt = Attempt.model_validate(
                {**attempt.model_dump(), "state": "running", "started_at": datetime.now(UTC)}
            )
            self.journal.update_attempt(attempt)
            if on_started is not None:
                on_started(attempt)
        except Exception:
            raise PipelineError(
                "publication_outcome_unknown", attempt_id=attempt.attempt_id
            ) from None
        try:
            trace = TraceRecorder(self.journal, self.files, attempt.attempt_id, origin=origin)
        except Exception:
            raise PipelineError(
                "publication_outcome_unknown", attempt_id=attempt.attempt_id
            ) from None
        pages: list[PageObservation] = []
        receipts: list[WorkerReceipt] = []
        artifacts: list[Artifact] = []
        stage, current_page = "attempt", None
        # Finite transport/file ceilings derived from U1 counts and permitted rendered pixels.
        page_budget = (
            2048
            * (
                profile.limits.max_page_characters
                + profile.limits.max_page_regions
                + profile.limits.max_page_tokens
            )
            + 8 * profile.limits.max_page_pixels
        )
        record_budget = page_budget * source.page_count

        def check() -> None:
            if cancelled is not None and cancelled.is_set():
                raise WorkerError("attempt_interrupted")
            if time.monotonic() >= deadline:
                raise WorkerError(
                    "stage_timeout",
                    limit_name="attempt_deadline_seconds",
                    configured_limit=profile.limits.attempt_deadline_seconds,
                    observed_value=time.monotonic() - origin,
                )

        def store(
            data: bytes, *, media: str = "application/json", kind: str = "trace_diagnostic"
        ) -> Artifact:
            check()
            if kind == "page_observation":
                artifact = trace.store_artifact(
                    (data,), kind="page_observation", media_type=media, max_bytes=record_budget
                )
            else:
                artifact = trace.store_artifact(
                    (data,),
                    kind=cast(Literal["model_request", "model_response", "trace_diagnostic"], kind)
                    if kind in {"model_request", "model_response"}
                    else "trace_diagnostic",
                    media_type=media,
                    max_bytes=record_budget,
                )
            artifacts.append(artifact)
            check()
            return artifact

        def run(request: Request, *, page: bool, page_deadline: float | None = None) -> Reply:
            check()
            job_deadline = (
                min(deadline, time.monotonic() + profile.limits.page_deadline_seconds)
                if page
                else deadline
            )
            if page_deadline is not None:
                job_deadline = min(job_deadline, page_deadline)
            name = (
                "attempt_deadline_seconds"
                if job_deadline == deadline
                else "model_call_seconds"
                if isinstance(request, DocumentLLMRequest)
                else "page_deadline_seconds"
            )
            allowance = getattr(profile.limits, name)
            if self.routed and name == "page_deadline_seconds":
                allowance = min(60.0, allowance)
            try:
                reply, receipt = self.worker.run(
                    request,
                    lock_fd=lock_fd,
                    deadline=job_deadline,
                    limit_name=name,
                    configured_limit=allowance,
                    max_input_bytes=max(record_budget, 2 * profile.limits.max_upload_bytes),
                    max_output_bytes=page_budget if page else record_budget,
                    **({"cancelled": cancelled} if cancelled is not None else {}),
                )
            except WorkerError as error:
                if error.receipt is not None:
                    receipts.append(error.receipt)
                raise
            receipts.append(receipt)
            check()
            receipt_artifact = store(receipt.model_dump_json().encode())
            trace.emit(
                "artifacts",
                "succeeded",
                page_number=current_page,
                artifact_ids=(receipt_artifact.artifact_id,),
            )
            if isinstance(reply, ErrorReply):
                raise WorkerError(
                    reply.code,
                    receipt=None,
                    limit_name=reply.limit_name,
                    configured_limit=reply.configured_limit,
                    observed_value=reply.observed_value,
                )
            return reply

        def diagnostic(data: bytes, media: str) -> Artifact:
            # Bounded failure evidence may be retained after a deadline; never publication.
            artifact = trace.store_artifact(
                (data,), kind="trace_diagnostic", media_type=media, max_bytes=record_budget
            )
            artifacts.append(artifact)
            trace.emit(
                "artifacts",
                "succeeded",
                page_number=current_page,
                artifact_ids=(artifact.artifact_id,),
            )
            return artifact

        def retain_page(updated: PageObservation) -> None:
            index = updated.page_number - 1
            if (
                not 0 <= index < len(pages)
                or updated.observation_id != pages[index].observation_id
                or updated.attempt_id != attempt.attempt_id
                or updated.state != "observing"
            ):
                raise WorkerError("invalid_worker_response")
            # Journal permits observing -> observed/failed, never observing -> observing.
            # Durable append-only artifacts/events retain intermediate acquisitions; write
            # the final page snapshot once, including on the outer failure path.
            pages[index] = updated

        try:
            trace.emit("attempt", "started")
            artifacts.append(trace.store_manifest(max_bytes=record_budget))
            review = self._review_record()
            if review is not None:
                store(review)
            if source.byte_count > profile.limits.max_upload_bytes:
                raise WorkerError(
                    "upload_too_large",
                    limit_name="max_upload_bytes",
                    configured_limit=profile.limits.max_upload_bytes,
                    observed_value=source.byte_count,
                )
            if source.page_count > profile.limits.max_pages:
                raise WorkerError(
                    "page_limit_exceeded",
                    limit_name="max_pages",
                    configured_limit=profile.limits.max_pages,
                    observed_value=source.page_count,
                )
            for number in range(1, source.page_count + 1):
                page = PageObservation(
                    observation_id=uuid4(),
                    attempt_id=attempt.attempt_id,
                    page_number=number,
                    state="pending",
                    method=None,
                    routing_signals=None,
                    geometry=None,
                    text=None,
                    regions=(),
                    tokens=(),
                    source_artifact_ids=(source.artifact_id,),
                    error=None,
                )
                self.journal.save_page(page)
                pages.append(page)
            stage = "artifacts"
            original = self.files.read_bytes(
                source.artifact_id,
                lookup=self.journal.get_artifact,
                max_bytes=profile.limits.max_upload_bytes,
            )
            if (
                len(original) != source.byte_count
                or hashlib.sha256(original).hexdigest() != source.content_sha256
            ):
                raise WorkerError("artifact_hash_mismatch")
            for index, page in enumerate(pages):
                stage, current_page = "observation", page.page_number
                page_deadline = min(
                    deadline,
                    time.monotonic()
                    + (
                        min(60.0, profile.limits.page_deadline_seconds)
                        if self.routed
                        else profile.limits.page_deadline_seconds
                    ),
                )
                page = PageObservation.model_validate({**page.model_dump(), "state": "observing"})
                self.journal.save_page(page)
                pages[index] = page
                trace.emit(stage, "started", page_number=current_page)
                reply = run(
                    NativeRequest(
                        operation="native",
                        source=source,
                        profile=profile,
                        attempt_id=attempt.attempt_id,
                        observation_id=page.observation_id,
                        page_number=current_page,
                        data_base64=base64.b64encode(original).decode("ascii"),
                    ),
                    page=True,
                    page_deadline=page_deadline if self.routed else None,
                )
                if not isinstance(reply, NativeReply):
                    raise WorkerError("invalid_worker_response")
                observed = reply.observation
                if (
                    observed.observation_id != page.observation_id
                    or observed.attempt_id != attempt.attempt_id
                    or observed.page_number != current_page
                    or observed.state != "observing"
                    or observed.method != "native"
                    or reply.capture.observation_id != page.observation_id
                    or reply.capture.source_sha256 != source.content_sha256
                    or observed.source_artifact_ids != (source.artifact_id,)
                ):
                    raise WorkerError("invalid_worker_response")
                capture = store(reply.capture.model_dump_json().encode())
                bitmap = base64.b64decode(reply.preview_base64, validate=True)
                preview = store(bitmap, media="image/png")
                observed = PageObservation.model_validate(
                    {
                        **observed.model_dump(),
                        "source_artifact_ids": (
                            source.artifact_id,
                            capture.artifact_id,
                            preview.artifact_id,
                        ),
                    }
                )
                pages[index] = observed
                observed = self._finish_observation(
                    _PageContext(
                        source=source,
                        attempt=attempt,
                        profile=profile,
                        observed=observed,
                        native=reply,
                        bitmap=bitmap,
                        deadline=page_deadline,
                        lock_fd=lock_fd,
                        cancelled=cancelled,
                        diagnostic=diagnostic,
                        retain=retain_page,
                        check=check,
                        receipts=receipts,
                    )
                )
                observed = PageObservation.model_validate(
                    {**observed.model_dump(), "state": "observed"}
                )
                self.journal.save_page(observed)
                pages[index] = observed
                observation_artifact = store(
                    observed.model_dump_json().encode(), kind="page_observation"
                )
                trace.emit(
                    stage,
                    "succeeded",
                    page_number=current_page,
                    artifact_ids=(
                        capture.artifact_id,
                        preview.artifact_id,
                        observation_artifact.artifact_id,
                    ),
                )
            stage, current_page = "mapping", None
            trace.emit(stage, "started")
            mapped, units, model_calls = self._map_observations(
                source, document, attempt, profile, tuple(pages), run, store, deadline=deadline
            )
            mapping_artifact = store(mapped.model_dump_json().encode())
            trace.emit(stage, "succeeded", artifact_ids=(mapping_artifact.artifact_id,))
            stage = "candidate"
            if mapped.proposal is None:
                raise WorkerError("invalid_worker_response")
            trace.emit(stage, "started")
            candidate = CandidateExtraction.model_validate(
                {
                    **mapped.proposal.model_dump(),
                    "schema_version": SCHEMA_VERSION,
                    "document_id": document.document_id,
                    "attempt_id": attempt.attempt_id,
                    "extraction_id": uuid4(),
                    "pipeline_id": attempt.version_manifest.pipeline_id,
                    "document_type": mapped.boundary.document_type,
                    "document_type_evidence": tuple(
                        ref
                        for a in mapped.boundary.anchors
                        if a.kind in {"identity", "type"}
                        for ref in a.evidence
                    ),
                    "page_outcomes": tuple(
                        PageOutcome(
                            observation_id=p.observation_id,
                            attempt_id=attempt.attempt_id,
                            page_number=p.page_number,
                            state="observed",
                            method=p.method,
                            error=None,
                        )
                        for p in pages
                    ),
                    "findings": mapped.findings,
                    "processing_outcome": "complete",
                    "proposal_only": True,
                }
            )
            resolver = EvidenceResolver(source, document, attempt, tuple(pages))
            for ref in candidate.all_evidence():
                check()
                if ref.unit_id is None:
                    resolver.resolve(ref)
                else:
                    unit = next(u for u in units if u.unit_id == ref.unit_id)
                    call = next(c for c in model_calls if c.call_id == ref.call_id)
                    roles = {role for role, refs in candidate.mapping_fields() if ref in refs}
                    if unit.kind == "document":
                        from extraction_workbench.document_llm import resolve_document_reference

                        resolve_document_reference(
                            resolver, ref, unit, call, next(iter(roles), unit.expected_roles[0])
                        )
                    else:
                        resolver.resolve_model(
                            ref,
                            unit=unit,
                            call=call,
                            role=next(iter(roles), unit.expected_roles[0]),
                        )
            check()
            artifact = self.files.put(
                (candidate.model_dump_json().encode(),),
                kind="candidate",
                media_type="application/json",
                max_bytes=record_budget,
            )
            artifacts.append(artifact)
            terminal = Attempt.model_validate(
                {**attempt.model_dump(), "state": "succeeded", "finished_at": datetime.now(UTC)}
            )
            envelope = CandidateEnvelope(
                source=source,
                document=document,
                attempt=terminal,
                observations=tuple(pages),
                units=units,
                model_calls=model_calls,
                mode=self.processing_mode,
                currency_policy=profile.currency_policy,
                candidate_record=Candidate(
                    candidate_id=candidate.extraction_id,
                    attempt_id=attempt.attempt_id,
                    schema_version="extract-v1",
                    candidate_artifact_id=artifact.artifact_id,
                    proposal_only=True,
                ),
                candidate=candidate,
            )

            def verify(record: Artifact) -> bytes:
                check()
                data = self.files.read_bytes(
                    record.artifact_id,
                    lookup=lambda identity: (
                        artifact
                        if identity == artifact.artifact_id
                        else self.journal.get_artifact(identity)
                    ),
                    max_bytes=record_budget,
                )
                check()
                return data

            with _publication_guard(
                self.journal, deadline, profile.limits.attempt_deadline_seconds, cancelled
            ):
                self.journal.publish(envelope, artifact, verify=verify)
            trace.emit(stage, "succeeded", artifact_ids=(artifact.artifact_id,))
            trace.emit("attempt", "succeeded")
            return PipelineRun(
                attempt=terminal,
                candidate=candidate,
                observations=tuple(pages),
                workers=tuple(receipts),
                artifacts=tuple(artifacts),
            )
        except (Exception, KeyboardInterrupt) as error:
            try:
                saved = self.journal.get_attempt(attempt.attempt_id)
            except Exception:
                raise PipelineError(
                    "publication_outcome_unknown", attempt_id=attempt.attempt_id
                ) from None
            if saved is None or saved.state != "running":
                raise PipelineError(
                    "publication_outcome_unknown", attempt_id=attempt.attempt_id
                ) from None
            code = (
                "attempt_interrupted"
                if isinstance(error, KeyboardInterrupt)
                else str(error)
                if isinstance(error, (WorkerError, ArtifactError))
                else "journal_write_failed"
                if isinstance(error, JournalError)
                else "stage_failed"
            )
            timed_out = (
                code not in {"attempt_interrupted", "worker_cleanup_failed"}
                and time.monotonic() >= deadline
            )
            reason = _failure(
                "stage_timeout" if timed_out else code,
                stage,
                attempt,
                page=current_page,
                limit_name="attempt_deadline_seconds"
                if timed_out
                else getattr(error, "limit_name", None),
                configured=profile.limits.attempt_deadline_seconds
                if timed_out
                else getattr(error, "configured_limit", None),
                observed=time.monotonic() - origin
                if timed_out
                else getattr(error, "observed_value", None),
            )
            if current_page is not None:
                index = current_page - 1
                if pages[index].state == "observing":
                    failed_page = PageObservation.model_validate(
                        {**pages[index].model_dump(), "state": "failed", "error": reason}
                    )
                    try:
                        self.journal.save_page(failed_page)
                    except Exception:
                        raise PipelineError(
                            "publication_outcome_unknown", attempt_id=attempt.attempt_id
                        ) from None
                    pages[index] = failed_page
            # Retain receipt evidence where storage permits; never conceal terminal uncertainty.
            try:
                receipt_artifact = trace.store_artifact(
                    (json.dumps([r.model_dump(mode="json") for r in receipts]).encode(),),
                    kind="trace_diagnostic",
                    media_type="application/json",
                    max_bytes=record_budget,
                )
                artifacts.append(receipt_artifact)
                trace.emit(
                    stage,
                    "failed",
                    page_number=current_page,
                    error=reason,
                    artifact_ids=(receipt_artifact.artifact_id,),
                )
            except Exception:
                pass
            terminal = Attempt.model_validate(
                {
                    **attempt.model_dump(),
                    "state": "interrupted" if code == "attempt_interrupted" else "failed",
                    "finished_at": datetime.now(UTC),
                    "reason": reason,
                }
            )
            try:
                self.journal.update_attempt(terminal)
            except Exception:
                raise PipelineError(
                    "publication_outcome_unknown", attempt_id=attempt.attempt_id
                ) from None
            return PipelineRun(
                attempt=terminal,
                candidate=None,
                observations=tuple(pages),
                workers=tuple(receipts),
                artifacts=tuple(artifacts),
            )

    def _map_observations(
        self,
        source: SourceObject,
        document: Document,
        attempt: Attempt,
        profile: ProcessingProfile,
        pages: tuple[PageObservation, ...],
        run: Callable[..., Reply],
        store: Callable[..., Artifact],
        *,
        deadline: float,
    ) -> tuple[RulesMappingResult, tuple[MappingUnit, ...], tuple[ModelCall, ...]]:
        reply = run(
            self._rules_request(source, document, attempt, profile, pages),
            page=False,
        )
        if not isinstance(reply, RulesReply):
            raise WorkerError("invalid_worker_response")
        mapped = reply.result
        if self.pipeline_version in {
            STACKED_PIPELINE_VERSION,
            STACKED_OCR_PIPELINE_VERSION,
            "extract-stacked-native-pipeline-v2",
            "extract-audited-stacked-routed-pipeline-v2",
        } and (
            mapped.rules_version
            not in (
                (
                    ROBUST_RULES_VERSION
                    if getattr(self, "robust", False)
                    else STACKED_OCR_RULES_VERSION
                    if self.pipeline_version == STACKED_OCR_PIPELINE_VERSION
                    else STACKED_RULES_VERSION
                ),
                "extract-swedish-invoice-rules-v1",
            )
            or mapped.boundary.policy_version
            not in (
                (ROBUST_PAIR_VERSION if getattr(self, "robust", False) else VERTICAL_PAIR_VERSION),
                "extract-boundary-swedish-invoice-v1",
            )
            or (
                (mapped.rules_version == "extract-swedish-invoice-rules-v1")
                != (mapped.boundary.policy_version == "extract-boundary-swedish-invoice-v1")
            )
        ):
            raise WorkerError("invalid_worker_response")
        if (
            mapped.source_sha256,
            mapped.document_id,
            mapped.attempt_id,
            mapped.pipeline_id,
            mapped.configuration_sha256,
        ) != (
            source.content_sha256,
            document.document_id,
            attempt.attempt_id,
            attempt.version_manifest.pipeline_id,
            profile.configuration_sha256,
        ):
            raise WorkerError("invalid_worker_response")
        if not mapped.mapped or mapped.proposal is None:
            reason = mapped.failure
            raise WorkerError(reason.code if reason else "invalid_worker_response")
        units = self._units(attempt, pages, mapped)
        for unit in units:
            self.journal.save_unit(unit.model_copy(update={"state": "pending"}))
            self.journal.save_unit(unit.model_copy(update={"state": "mapping"}))
            self.journal.save_unit(unit)
        return mapped, units, ()

    def _preflight(self, profile: ProcessingProfile) -> None:
        pass

    def _version_manifest(self, profile: ProcessingProfile) -> VersionManifest:
        return _manifest(profile, self.project_root, pipeline_version=self.pipeline_version)

    def _review_record(self) -> bytes | None:
        return None

    def _rules_request(
        self,
        source: SourceObject,
        document: Document,
        attempt: Attempt,
        profile: ProcessingProfile,
        observations: tuple[PageObservation, ...],
    ) -> Request:
        return RulesRequest(
            operation="rules",
            source=source,
            document=document,
            attempt=attempt,
            profile=profile,
            observations=observations,
        )

    def _finish_observation(self, context: _PageContext) -> PageObservation:
        """Original native-only behavior; routed execution explicitly overrides this hook."""
        policy, observed = context.profile.routing, context.observed
        signals = observed.routing_signals
        raw_text = context.native.capture.raw_text
        corrupt = (
            "\ufffd" in raw_text
            or "(cid:" in raw_text
            or any(not c.isprintable() and not c.isspace() for c in raw_text)
        )
        if (
            signals is None
            or signals.nonspace_characters < policy.minimum_nonwhitespace_characters
            or signals.word_count < policy.minimum_words
            or signals.printable_ratio < policy.minimum_printable_fraction
            or signals.invalid_boxes
            or corrupt
            or not observed.regions
        ):
            raise WorkerError("no_usable_text")
        return observed

    @staticmethod
    def _units(
        attempt: Attempt, pages: tuple[PageObservation, ...], mapped: RulesMappingResult
    ) -> tuple[MappingUnit, ...]:
        # One finite host rules coverage unit per page, not a model input planner.
        tokens_by_region: dict[UUID, list[UUID]] = {
            r.region_id: [] for p in pages for r in p.regions
        }
        for page in pages:
            for token in page.tokens:
                tokens_by_region[token.region_id].append(token.token_id)
        expected = {
            r.region_id: (p.observation_id, p.page_number, tuple(tokens_by_region[r.region_id]))
            for p in pages
            for r in p.regions
        }
        if (
            not mapped.boundary.accepted
            or Counter(c.region_id for c in mapped.coverage) != Counter({r: 1 for r in expected})
            or any(
                expected.get(c.region_id) != (c.observation_id, c.page_number, c.token_ids)
                for c in mapped.coverage
            )
        ):
            raise WorkerError("invalid_worker_response")
        return tuple(
            MappingUnit(
                unit_id=uuid4(),
                attempt_id=attempt.attempt_id,
                primary_page=p.page_number,
                page_numbers=(p.page_number,),
                kind="table",
                expected_roles=_ROLES,
                primary_region_ids=tuple(r.region_id for r in p.regions),
                primary_token_ids=tuple(t.token_id for t in p.tokens),
                context_token_ids=(),
                input_sha256=canonical_sha256(p),
                state="mapped",
                error=None,
            )
            for p in pages
        )


class StackedNativePipeline(NativePipeline):
    """Explicit native-layout policy; API/UI and omitted CLI option remain legacy."""

    robust = False
    pipeline_version = STACKED_PIPELINE_VERSION

    def _version_manifest(self, profile: ProcessingProfile) -> VersionManifest:
        return _manifest(
            profile,
            self.project_root,
            pipeline_version=self.pipeline_version,
            stacked=True,
            robust=self.robust,
        )

    def _rules_request(
        self,
        source: SourceObject,
        document: Document,
        attempt: Attempt,
        profile: ProcessingProfile,
        observations: tuple[PageObservation, ...],
    ) -> Request:
        return StackedRulesRequest(
            operation="stacked_rules",
            native_layout="stacked-v2" if self.robust else "stacked-v1",
            source=source,
            document=document,
            attempt=attempt,
            profile=profile,
            observations=observations,
        )


class RoutedPipeline(NativePipeline):
    """Explicit library entry only. Existing CLI/API keep the native-only pipeline."""

    pipeline_version = "extract-routed-pipeline-v1"
    routed = True

    def __init__(
        self,
        journal: Journal,
        files: ArtifactStore,
        *,
        worker: OwnedWorker | None = None,
        ocr_probe: OCRProbe | None = None,
        project_root: Path | None = None,
    ) -> None:
        super().__init__(journal, files, worker=worker, project_root=project_root)
        self.ocr_probe = ocr_probe if ocr_probe is not None else OCRProbe()

    @staticmethod
    def _page_check(context: _PageContext) -> None:
        context.check()
        if time.monotonic() >= context.deadline:
            allowance = min(60.0, context.profile.limits.page_deadline_seconds)
            raise WorkerError(
                "stage_timeout",
                limit_name="page_deadline_seconds",
                configured_limit=allowance,
                observed_value=allowance + max(0.0, time.monotonic() - context.deadline),
            )

    def _finish_observation(self, context: _PageContext) -> PageObservation:
        observed, profile = context.observed, context.profile

        def retain(data: bytes, media: str = "application/json") -> None:
            nonlocal observed
            artifact = context.diagnostic(data, media)
            observed = PageObservation.model_validate(
                {
                    **observed.model_dump(),
                    "source_artifact_ids": (*observed.source_artifact_ids, artifact.artifact_id),
                }
            )
            context.retain(observed)

        try:
            decision = decide_native(observed, context.native.capture.raw_text, profile.routing)
            record = RoutingRecord(
                version="extract-routing-v1",
                source_sha256=context.source.content_sha256,
                document_id=context.attempt.document_id,
                attempt_id=context.attempt.attempt_id,
                observation_id=observed.observation_id,
                page_number=observed.page_number,
                configuration_sha256=profile.configuration_sha256,
                native=observed,
                decision=decision,
                configured_engine=profile.ocr.engine,
            )
            retain(record.model_dump_json().encode())
            assert observed.routing_signals is not None
            observed = PageObservation.model_validate(
                {
                    **observed.model_dump(),
                    "routing_signals": observed.routing_signals.model_copy(
                        update={
                            "reason": "native_selected_v1"
                            if decision.method == "native"
                            else "ocr_required_v1:" + ",".join(decision.failures)
                        }
                    ),
                }
            )
            context.retain(observed)
            self._page_check(context)
            if decision.method == "native":
                return observed
            assert observed.geometry is not None
            binding = OCRInput(
                source_sha256=context.source.content_sha256,
                page_number=observed.page_number,
                input_sha256=sha256(context.bitmap),
                state="rendered_bitmap",
                geometry=observed.geometry,
            )
            batch = None
            error_code = None
            diagnostic_type = None
            if not isinstance(profile.ocr, DeclaredOCR):
                error_code = "ocr_unprovisioned"
            else:

                def prepared_sink(prepared: PreparedOCR) -> None:
                    retain(prepared.bitmap, "image/png")

                batch = run_trials(
                    context.bitmap,
                    binding,
                    profile,
                    rotations=(0,),
                    deadline=context.deadline,
                    cancelled=context.cancelled,
                    probe=self.ocr_probe,
                    prepared_sink=prepared_sink,
                    lock_fd=context.lock_fd,
                )
                for trial in batch.trials:
                    if trial.receipt is not None:
                        context.receipts.append(
                            WorkerReceipt.model_validate(trial.receipt.model_dump())
                        )
                if batch.status != "complete":
                    error_code = batch.trials[0].error_code or "ocr_provider_failed"
                    diagnostic_type = batch.trials[0].diagnostic_type
            bound = BoundOCRTrials(
                version="extract-ocr-trials-bound-v1",
                source_sha256=context.source.content_sha256,
                document_id=context.attempt.document_id,
                attempt_id=context.attempt.attempt_id,
                observation_id=observed.observation_id,
                page_number=observed.page_number,
                input=binding,
                trials=batch,
                error_code=error_code,
                diagnostic_type=diagnostic_type,
            )
            retain(bound.model_dump_json().encode())
            if error_code:
                if error_code == "ocr_cancelled":
                    raise WorkerError("attempt_interrupted")
                self._page_check(context)
                if error_code == "ocr_timeout":
                    raise WorkerError(
                        "stage_timeout",
                        limit_name="page_deadline_seconds",
                        configured_limit=min(60.0, profile.limits.page_deadline_seconds),
                        observed_value=min(60.0, profile.limits.page_deadline_seconds),
                    )
                if error_code == "ocr_response_limit_exceeded":
                    receipt = batch.trials[0].receipt if batch is not None else None
                    raise WorkerError(
                        "response_limit_exceeded",
                        limit_name="provider_response_bytes",
                        configured_limit=profile.limits.provider_response_bytes,
                        observed_value=(
                            receipt.output_bytes
                            if receipt is not None
                            and receipt.output_bytes > profile.limits.provider_response_bytes
                            else None
                        ),
                    )
                if error_code in {"ocr_invalid_geometry", "ocr_source_geometry_mismatch"}:
                    raise WorkerError("invalid_geometry")
                if error_code in {"ocr_bitmap_identity_mismatch", "ocr_region_identity_mismatch"}:
                    raise WorkerError("invalid_evidence")
                raise WorkerError("provider_unavailable")
            assert batch is not None
            selected = select_trial(batch, 0)
            observed = adapt_ocr(observed, selected, binding, profile)
            context.retain(observed)
            self._page_check(context)
            return observed
        except RoutingError as error:
            raise WorkerError(
                error.code,
                limit_name=error.limit_name,
                configured_limit=error.configured_limit,
                observed_value=error.observed_value,
            ) from None
        except OCRError as error:
            raise WorkerError("provider_unavailable") from error


class AuditedRoutedPipeline(RoutedPipeline):
    """Explicit accepted-review entry. Default API/CLI and ungated rules jobs are unchanged."""

    pipeline_version = "extract-audited-routed-pipeline-v1"

    def __init__(
        self,
        journal: Journal,
        files: ArtifactStore,
        *,
        audit: AuditAuthorization,
        worker: OwnedWorker | None = None,
        ocr_probe: OCRProbe | None = None,
        project_root: Path | None = None,
    ) -> None:
        self.audit = AuditAuthorization.model_validate(audit)
        super().__init__(
            journal, files, worker=worker, ocr_probe=ocr_probe, project_root=project_root
        )

    def _preflight(self, profile: ProcessingProfile) -> None:
        try:
            verify_audit(self.audit, profile)
        except AuditGateError:
            raise PipelineError("audit_gate_rejected") from None

    def _version_manifest(self, profile: ProcessingProfile) -> VersionManifest:
        return _manifest(
            profile, self.project_root, pipeline_version=self.pipeline_version, audit=self.audit
        )

    def _review_record(self) -> bytes:
        return self.audit.model_dump_json().encode()

    def _rules_request(
        self,
        source: SourceObject,
        document: Document,
        attempt: Attempt,
        profile: ProcessingProfile,
        observations: tuple[PageObservation, ...],
    ) -> Request:
        self._preflight(profile)
        return AuditedRulesRequest(
            operation="audited_rules",
            source=source,
            document=document,
            attempt=attempt,
            profile=profile,
            observations=observations,
            audit=self.audit,
        )


class AuditedStackedRoutedPipeline(AuditedRoutedPipeline):
    """Current hash-bound review plus stacked layout, explicitly selected by operator."""

    robust = False
    pipeline_version = STACKED_OCR_PIPELINE_VERSION

    def _version_manifest(self, profile: ProcessingProfile) -> VersionManifest:
        return _manifest(
            profile,
            self.project_root,
            pipeline_version=self.pipeline_version,
            audit=self.audit,
            stacked=True,
            robust=self.robust,
        )

    def _rules_request(
        self,
        source: SourceObject,
        document: Document,
        attempt: Attempt,
        profile: ProcessingProfile,
        observations: tuple[PageObservation, ...],
    ) -> Request:
        self._preflight(profile)
        return AuditedStackedRulesRequest(
            operation="audited_stacked_rules",
            native_layout="stacked-v2" if self.robust else "stacked-v1",
            source=source,
            document=document,
            attempt=attempt,
            profile=profile,
            observations=observations,
            audit=self.audit,
        )


class RobustNativePipeline(StackedNativePipeline):
    robust = True
    pipeline_version = "extract-stacked-native-pipeline-v2"


class RobustAuditedRoutedPipeline(AuditedStackedRoutedPipeline):
    robust = True
    pipeline_version = "extract-audited-stacked-routed-pipeline-v2"


class ModelMappingStage:
    """Explicit saved-observation mapping entry; never selected by public CLI/API.

    The caller owns acquisition and supplies an already running, correctly versioned attempt.
    This stage freezes declarations, maps, merges and publishes or records a terminal failure.
    Real-provider acquisition/execution is never implicit in construction or manifest creation.
    """

    pipeline_version = "extract-model-mapping-v1"

    def __init__(
        self,
        journal: Journal,
        files: ArtifactStore,
        *,
        compatibility_root: Path,
        compatibility_source_revision: ProbeSourceRevision,
        identity: ModelIdentity,
        probe: ModelProbe | None = None,
        boundary_policy: BoundaryPolicy = BOUNDARY_VERSION,
        source_plan_sha256: str | None = None,
        source_declaration_sha256: str | None = None,
    ) -> None:
        if (
            boundary_policy not in {BOUNDARY_VERSION, LABEL_PAIR_VERSION, VERTICAL_PAIR_VERSION}
            or (source_plan_sha256 is None) != (source_declaration_sha256 is None)
            or (boundary_policy != BOUNDARY_VERSION and source_plan_sha256 is None)
            or any(
                not isinstance(value, str)
                or len(value) != 64
                or any(c not in "0123456789abcdef" for c in value)
                for value in (source_plan_sha256, source_declaration_sha256)
                if value is not None
            )
        ):
            raise PipelineError("invalid_source_plan_identity")
        self.boundary_policy = boundary_policy
        self.source_plan_sha256 = source_plan_sha256
        self.source_declaration_sha256 = source_declaration_sha256
        self.journal, self.files = journal, files
        self.project_root = Path(__file__).resolve().parents[2]
        database = journal.engine.url.database
        if database is None:
            raise PipelineError("invalid_pipeline_storage")
        path = Path(database).resolve(strict=True)
        self.lock_path = path.with_name(path.name + ".processing.lock")
        self.compatibility_root = compatibility_root
        self.compatibility_source_revision = compatibility_source_revision
        self.identity = ModelIdentity.model_validate_json(identity.model_dump_json())
        self.probe = probe if probe is not None else ModelProbe()

    def version_manifest(self, profile: ProcessingProfile) -> VersionManifest:
        """Bind the new mapping implementation and fixed provider policy before observations."""
        base = _manifest(profile, self.project_root, pipeline_version=self.pipeline_version)
        identities = tuple(v for v in base.identities if v.component not in {"manifest", "schema"})
        if self.boundary_policy != BOUNDARY_VERSION:
            identities = tuple(
                v.model_copy(update={"version": (v.version or "") + "/" + self.boundary_policy})
                if v.component == "code"
                else v
                for v in identities
            )
        if self.source_plan_sha256 is not None:
            identities += (
                VersionIdentity(
                    component="dataset",
                    version=f"extract-source-plan-v1/{self.source_declaration_sha256}",
                    content_sha256=self.source_plan_sha256,
                ),
            )
        package = Path(__file__).resolve().parent
        return build_manifest(
            identities
            + (
                VersionIdentity(
                    component="model",
                    version=self.identity.model_tag,
                    content_sha256=self.identity.model_digest,
                ),
                VersionIdentity(
                    component="tokenizer",
                    version="extract-local-counting-v1",
                    content_sha256=self.identity.counting_sha256,
                ),
                VersionIdentity(
                    component="prompt",
                    version="quotes-v3",
                    content_sha256=sha(
                        prompt_template("quotes-v3", "initial")
                        + prompt_template("quotes-v3", "repair")
                    ),
                ),
                VersionIdentity(
                    component="schema",
                    version="extract-model-quote-and-host-v1",
                    content_sha256=sha(
                        (package / "contracts.py").read_bytes()
                        + (package / "provider_contracts.py").read_bytes()
                    ),
                ),
            ),
            mode="model",
            evaluation=self.source_plan_sha256 is not None,
        )

    def _compatibility(self, profile: ProcessingProfile) -> None:
        verify_compatibility(
            self.compatibility_root,
            profile,
            self.identity,
            prompt_revision="quotes-v3",
            source_revision=self.compatibility_source_revision,
        )

    def run(
        self,
        source: SourceObject,
        document: Document,
        attempt: Attempt,
        observations: tuple[PageObservation, ...],
        declarations: tuple[UnitDeclaration, ...],
        profile: ProcessingProfile,
        *,
        deadline: float,
        cancelled: Event | None = None,
    ) -> PipelineRun:
        # Do not reset an existing unit history or create a new call budget by rerunning a stage.
        if (
            not isinstance(deadline, (int, float))
            or isinstance(deadline, bool)
            or not math.isfinite(deadline)
            or deadline > time.monotonic() + profile.limits.attempt_deadline_seconds
            or attempt.state != "running"
            or self.journal.get_attempt(attempt.attempt_id) != attempt
            or self.journal.get_source(source.content_sha256) != source
            or self.journal.get_document(document.document_id) != document
            or (
                self.source_declaration_sha256 is not None
                and declarations_sha256(declarations) != self.source_declaration_sha256
            )
        ):
            raise PipelineError("invalid_model_mapping_request")
        with OwnershipLock(self.lock_path) as owner:
            with self.journal.engine.connect() as connection:
                count: int = connection.execute(
                    text("SELECT count(*) FROM mapping_units WHERE attempt_id=:id"),
                    {"id": str(attempt.attempt_id)},
                ).scalar_one()
                records: list[str] = list(
                    connection.execute(
                        text(
                            "SELECT record FROM page_observations "
                            "WHERE attempt_id=:id ORDER BY page_number"
                        ),
                        {"id": str(attempt.attempt_id)},
                    ).scalars()
                )
                saved = tuple(PageObservation.model_validate_json(raw) for raw in records)
            if (
                count
                or saved != observations
                or attempt.version_manifest != self.version_manifest(profile)
            ):
                raise PipelineError("invalid_model_mapping_request")
            self._compatibility(profile)
            self.files.read_bytes(
                source.artifact_id,
                lookup=self.journal.get_artifact,
                max_bytes=profile.limits.max_upload_bytes,
            )
            # The caller propagates its monotonic deadline; saved elapsed acquisition time
            # additionally prevents treating an old running attempt as a fresh full allowance.
            assert attempt.started_at is not None
            elapsed = max(0.0, (datetime.now(UTC) - attempt.started_at).total_seconds())
            deadline = min(
                deadline,
                time.monotonic() + max(0.0, profile.limits.attempt_deadline_seconds - elapsed),
            )
            return self._run_mapping(
                source,
                document,
                attempt,
                observations,
                declarations,
                profile,
                deadline,
                cancelled,
                owner.descriptor,
            )

    def _run_mapping(
        self,
        source: SourceObject,
        document: Document,
        attempt: Attempt,
        observations: tuple[PageObservation, ...],
        declarations: tuple[UnitDeclaration, ...],
        profile: ProcessingProfile,
        deadline: float,
        cancelled: Event | None,
        lock_fd: int,
    ) -> PipelineRun:
        artifacts: list[Artifact] = []
        receipts: list[WorkerReceipt] = []
        calls: list[ModelCall] = []
        completed: list[MappedModelUnit] = []
        units: list[MappingUnit] = []
        active: MappingUnit | None = None
        trace = TraceRecorder(self.journal, self.files, attempt.attempt_id)
        # Bound JSON transport diagnostics separately from original-source/page limits.
        budget = (
            12 * profile.limits.provider_response_bytes
            + 2048
            * (
                profile.limits.max_page_characters
                + profile.limits.max_page_regions
                + profile.limits.max_page_tokens
            )
            * source.page_count
        )

        def check() -> None:
            if cancelled is not None and cancelled.is_set():
                raise ModelError("model_cancelled")
            if time.monotonic() >= deadline:
                raise ModelError("stage_timeout")

        def failure(code: str) -> Failure:
            limit = (
                "attempt_deadline_seconds"
                if code == "stage_timeout"
                else "model_call_seconds"
                if code == "model_timeout"
                else None
            )
            return Failure(
                code=code,
                message="Model mapping failed; inspect its retained diagnostics.",
                stage="mapping",
                document_id=document.document_id,
                attempt_id=attempt.attempt_id,
                page_number=active.primary_page if active else None,
                unit_id=active.unit_id if active else None,
                limit_name=limit,
                configured_limit=getattr(profile.limits, limit) if limit else None,
                observed_value=None,
                retryable=False,
            )

        def store(data: bytes, kind: str = "trace_diagnostic") -> Artifact:
            # Failure diagnostics must still be retained when the execution deadline expires.
            artifact = self.files.put(
                (data,), kind=kind, media_type="application/json", max_bytes=budget
            )
            self.journal.register_artifact(
                artifact,
                attempt.attempt_id,
                verify=lambda _: self.files.read_bytes(
                    artifact.artifact_id, lookup=lambda _: artifact, max_bytes=budget
                ),
            )
            artifacts.append(artifact)
            return artifact

        try:
            check()
            boundary = check_document_boundary(
                source, document, attempt, observations, policy=self.boundary_policy
            )
            store(boundary.model_dump_json().encode())
            if boundary.failure:
                raise ModelError(boundary.failure.code)
            plan = freeze_mapping_units(
                source, document, attempt, observations, declarations, profile
            )
            if not {"header", "totals"} <= {u.unit.kind for u in plan.units}:
                raise ModelError("incomplete_source_coverage")
            store(plan.model_dump_json().encode())
            for frozen in plan.units:
                self.journal.save_unit(frozen.unit)
                units.append(frozen.unit)
            trace.emit("mapping", "started")
            for index, frozen in enumerate(plan.units):
                check()
                active = frozen.unit.model_copy(update={"state": "mapping"})
                self.journal.save_unit(active)
                prior = None
                repair_kind: Literal["syntax", "schema"] | None = None
                for number in (1, 2):
                    check()
                    call_deadline = min(
                        deadline, time.monotonic() + profile.limits.model_call_seconds
                    )
                    raw: dict[str, Any]
                    worker_error = None
                    try:
                        raw = self.probe.run_unit(
                            profile,
                            frozen,
                            expected_identity=self.identity,
                            repair_output=prior,
                            repair_kind=repair_kind,
                            deadline=call_deadline,
                            cancelled=cancelled,
                            prompt_revision="quotes-v3",
                            lock_fd=lock_fd,
                        )
                    except ModelError as error:
                        worker_error = error.code
                        raw = dict(
                            error_code=error.code,
                            events=error.events,
                            receipt=error.receipt.model_dump(mode="json")
                            if error.receipt
                            else None,
                        )
                    diagnostic = store(encoded(raw).encode(), "model_response")
                    if raw.get("receipt") is not None:
                        receipt = WorkerReceipt.model_validate(raw["receipt"])
                        receipts.append(receipt)
                        if not receipt.reaped or (worker_error is None and receipt.returncode != 0):
                            raise ModelError("invalid_model_worker_reply")
                    else:
                        raise ModelError(worker_error or "invalid_model_worker_reply")
                    events = raw.get("events")
                    if (
                        not isinstance(events, list)
                        or not events
                        or events[0].get("event") != "prepared"
                    ):
                        raise ModelError(worker_error or "invalid_model_worker_reply")
                    prepared = PreparedCall.model_validate_json(encoded(events[0]["call"]))
                    if (
                        prepared.identity != self.identity
                        or prepared.prepared.unit != frozen
                        or prepared.prompt_revision != "quotes-v3"
                        or prepared.prepared.phase != ("initial" if number == 1 else "repair")
                    ):
                        raise ModelError("invalid_model_worker_reply")
                    request = store(prepared.model_dump_json().encode(), "model_request")
                    result = None
                    response = None
                    code = worker_error
                    kind: (
                        Literal["syntax", "schema", "invalid_evidence", "semantic", "truncated"]
                        | None
                    ) = None
                    if worker_error is None:
                        payload = raw["result"]
                        if not isinstance(payload, dict) or payload.get(
                            "call"
                        ) != prepared.model_dump(mode="json"):
                            raise ModelError("invalid_model_worker_reply")
                        result = GenerationResult.model_validate_json(
                            encoded(payload["generation"])
                        )
                        if result.request_sha256 != prepared.request_sha256:
                            raise ModelError("invalid_model_worker_reply")
                        code = result.error_code
                        if (result.status == "passed") != (code is None):
                            raise ModelError("invalid_model_worker_reply")
                        if (
                            result.wire_base64 is not None
                            and sha(base64.b64decode(result.wire_base64, validate=True))
                            != result.wire_sha256
                        ):
                            raise ModelError("invalid_model_worker_reply")
                        if result.status == "passed":
                            if (
                                result.wire_base64 is None
                                or not result.wire_complete
                                or result.done_reason != "stop"
                                or result.usage.input_tokens != prepared.backend_expected_tokens
                                or result.usage.output_tokens is None
                                or result.usage.output_tokens
                                >= profile.limits.output_reserve_tokens
                            ):
                                code = "model_incompatible"
                            else:
                                checked_response(prepared, result, profile)
                                assert result.response is not None
                                response = anchor_quotes(
                                    result.response.encode(), frozen, profile
                                ).proposal
                                if frozen.unit.kind == "table" and tuple(
                                    r.group for r in response.rows
                                ) != tuple(range(len(frozen.content.groups))):
                                    code = "incomplete_source_coverage"
                        else:
                            if result.validation_error_kind not in {
                                None,
                                "syntax",
                                "schema",
                                "invalid_evidence",
                                "semantic",
                                "truncated",
                            }:
                                raise ModelError("invalid_model_worker_reply")
                            kind = cast(
                                Literal[
                                    "syntax", "schema", "invalid_evidence", "semantic", "truncated"
                                ]
                                | None,
                                result.validation_error_kind,
                            )
                            # Reproduce shape failure; coverage errors cannot be repaired.
                            if (
                                kind in {"syntax", "schema"}
                                and code == "invalid_model_output"
                                and result.response is not None
                            ):
                                try:
                                    anchor_quotes(result.response.encode(), frozen, profile)
                                except UnitContractError as error:
                                    if error.kind != kind:
                                        code = "invalid_model_worker_reply"
                                        kind = None
                                    elif kind == "schema":
                                        try:
                                            QuotedResponse.model_validate_json(result.response)
                                        except ValueError:
                                            pass
                                        else:
                                            code = "incomplete_source_coverage"
                                            kind = None
                                else:
                                    code = "invalid_model_worker_reply"
                                    kind = None
                    if time.monotonic() >= call_deadline:
                        code = "stage_timeout" if time.monotonic() >= deadline else "model_timeout"
                        kind = None
                    if cancelled is not None and cancelled.is_set():
                        code = "model_cancelled"
                        kind = None
                    call = ModelCall(
                        call_id=uuid4(),
                        unit_id=active.unit_id,
                        call_number=number,
                        unit_input_sha256=active.input_sha256,
                        model_sha256=self.identity.model_digest,
                        prompt_sha256=prepared.prepared.prompt_sha256,
                        schema_sha256=prepared.prepared.schema_sha256,
                        request_artifact_id=request.artifact_id,
                        response_artifact_id=diagnostic.artifact_id,
                        usage=result.usage
                        if result
                        else Usage(input_tokens=None, output_tokens=None),
                        duration=result.elapsed_seconds if result else receipts[-1].elapsed_seconds,
                        finish_reason=result.done_reason if result else None,
                        error=failure(code).model_copy(update={"stage": "model"}) if code else None,
                        validation_error_kind=kind,
                    )
                    self.journal.record_call(call)
                    calls.append(call)
                    trace.emit(
                        "model",
                        "failed" if code else "succeeded",
                        page_number=active.primary_page,
                        unit_id=active.unit_id,
                        call_id=call.call_id,
                        error=call.error,
                        artifact_ids=(request.artifact_id, diagnostic.artifact_id),
                        usage=call.usage,
                    )
                    if code is None:
                        assert response is not None
                        completed.append(
                            MappedModelUnit(frozen=frozen, call=call, response=response)
                        )
                        break
                    if (
                        number == 1
                        and code == "invalid_model_output"
                        and kind in {"syntax", "schema"}
                        and profile.limits.shape_repairs_per_unit == 1
                        and result is not None
                        and result.wire_complete
                        and result.done_reason == "stop"
                        and result.usage.input_tokens == prepared.backend_expected_tokens
                        and result.usage.output_tokens is not None
                        and result.usage.output_tokens < profile.limits.output_reserve_tokens
                    ):
                        assert result.response is not None
                        prior = result.response.encode()
                        repair_kind = cast(Literal["syntax", "schema"], kind)
                    else:
                        raise ModelError(code)
                active = active.model_copy(update={"state": "mapped"})
                units[index] = active
                self.journal.save_unit(active)
            check()
            proposal, findings = merge_model_units(
                source, document, attempt, observations, plan, tuple(completed), profile
            )
            candidate = CandidateExtraction.model_validate(
                dict(
                    **proposal.model_dump(),
                    schema_version=SCHEMA_VERSION,
                    document_id=document.document_id,
                    attempt_id=attempt.attempt_id,
                    extraction_id=uuid4(),
                    pipeline_id=attempt.version_manifest.pipeline_id,
                    document_type=boundary.document_type,
                    document_type_evidence=tuple(
                        ref
                        for anchor in boundary.anchors
                        if anchor.kind in {"identity", "type"}
                        for ref in anchor.evidence
                    ),
                    page_outcomes=tuple(
                        PageOutcome(
                            observation_id=p.observation_id,
                            attempt_id=p.attempt_id,
                            page_number=p.page_number,
                            state="observed",
                            method=p.method,
                            error=None,
                        )
                        for p in observations
                    ),
                    findings=findings,
                    processing_outcome="complete",
                    proposal_only=True,
                )
            )
            self._compatibility(profile)
            check()
            trace.emit("mapping", "succeeded")
            trace.emit("candidate", "started")
            artifact = store(candidate.model_dump_json().encode(), "candidate")
            terminal = attempt.model_copy(
                update={"state": "succeeded", "finished_at": datetime.now(UTC)}
            )
            envelope = CandidateEnvelope(
                source=source,
                document=document,
                attempt=terminal,
                observations=observations,
                units=tuple(units),
                model_calls=tuple(calls),
                mode="model",
                currency_policy=profile.currency_policy,
                candidate=candidate,
                candidate_record=Candidate(
                    candidate_id=candidate.extraction_id,
                    attempt_id=attempt.attempt_id,
                    schema_version="extract-v1",
                    candidate_artifact_id=artifact.artifact_id,
                    proposal_only=True,
                ),
            )
            with _publication_guard(
                self.journal, deadline, profile.limits.attempt_deadline_seconds, cancelled
            ):
                self.journal.publish(
                    envelope,
                    artifact,
                    verify=lambda a: self.files.read_bytes(
                        a.artifact_id, lookup=self.journal.get_artifact, max_bytes=budget
                    ),
                )
            trace.emit("candidate", "succeeded", artifact_ids=(artifact.artifact_id,))
            trace.emit("attempt", "succeeded")
            return PipelineRun(
                attempt=terminal,
                candidate=candidate,
                observations=observations,
                workers=tuple(receipts),
                artifacts=tuple(artifacts),
            )
        except (Exception, KeyboardInterrupt) as error:
            current = self.journal.get_attempt(attempt.attempt_id)
            if current is None or current.state != "running":
                raise PipelineError(
                    "publication_outcome_unknown", attempt_id=attempt.attempt_id
                ) from None
            code = (
                "model_cancelled"
                if isinstance(error, KeyboardInterrupt)
                or (isinstance(error, WorkerError) and str(error) == "attempt_interrupted")
                else error.code
                if isinstance(error, ModelError)
                else str(error)
                if isinstance(
                    error, (UnitContractError, NormalizationError, RulesMappingError, WorkerError)
                )
                else "stage_failed"
            )
            reason = failure(code)
            if isinstance(error, (NormalizationError, RulesMappingError, WorkerError)):
                reason = reason.model_copy(
                    update={
                        "limit_name": error.limit_name,
                        "configured_limit": error.configured_limit,
                        "observed_value": error.observed_value,
                    }
                )
            try:
                store(
                    encoded({"error_code": code, "diagnostic_type": type(error).__name__}).encode()
                )
                trace.emit(
                    "mapping",
                    "failed",
                    error=reason,
                    page_number=active.primary_page if active else None,
                    unit_id=active.unit_id if active else None,
                )
                if active is not None and active.state == "mapping":
                    self.journal.save_unit(
                        active.model_copy(update={"state": "failed", "error": reason})
                    )
                terminal = attempt.model_copy(
                    update={
                        "state": "interrupted" if code == "model_cancelled" else "failed",
                        "finished_at": datetime.now(UTC),
                        "reason": reason,
                    }
                )
                self.journal.update_attempt(terminal)
            except Exception:
                raise PipelineError(
                    "publication_outcome_unknown", attempt_id=attempt.attempt_id
                ) from None
            return PipelineRun(
                attempt=terminal,
                candidate=None,
                observations=observations,
                workers=tuple(receipts),
                artifacts=tuple(artifacts),
            )
