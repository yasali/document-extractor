"""Serial native rules execution, owned workers and existing transactional publication.

No schema creation, provider acquisition, public CLI/API, stage replay or artifact cleanup.
The operator supplies an already migrated journal and existing private artifact store.
"""

import base64
import hashlib
import json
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
    PageObservation,
    PageOutcome,
    SourceObject,
    StrictRecord,
    VersionIdentity,
    VersionManifest,
)
from extraction_workbench.evidence import EvidenceResolver
from extraction_workbench.mapping import (
    AUDITED_RULES_VERSION,
    BOUNDARY_VERSION,
    RULES_VERSION,
    RulesMappingResult,
)
from extraction_workbench.normalization import NORMALIZER_VERSION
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
    WORKER_VERSION,
    AuditedRulesRequest,
    ErrorReply,
    NativeReply,
    NativeRequest,
    OwnedWorker,
    OwnershipLock,
    Reply,
    Request,
    RulesReply,
    RulesRequest,
    WorkerError,
    WorkerReceipt,
)

PIPELINE_VERSION = "extract-native-pipeline-v1"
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
        message="Native processing failed; inspect its linked diagnostics.",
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
                    AUDITED_WORKER_VERSION if audit is not None else WORKER_VERSION,
                    AUDITED_RULES_VERSION if audit is not None else RULES_VERSION,
                    BOUNDARY_VERSION,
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
def _publication_guard(journal: Journal, deadline: float, maximum: float) -> Iterator[None]:
    """Check before each statement and commit; do not make an expired terminal publication."""

    def guard(*args: object) -> None:
        if time.monotonic() >= deadline:
            raise WorkerError(
                "stage_timeout",
                limit_name="attempt_deadline_seconds",
                configured_limit=maximum,
                observed_value=maximum + max(0.0, time.monotonic() - deadline),
            )

    event.listen(journal.engine, "before_cursor_execute", guard)
    event.listen(journal.engine, "commit", guard)
    try:
        yield
    finally:
        event.remove(journal.engine, "before_cursor_execute", guard)
        event.remove(journal.engine, "commit", guard)


class NativePipeline:
    pipeline_version = PIPELINE_VERSION
    routed = False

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
            if selected.mode != "rules" or not isinstance(document_id, UUID):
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
                    (data,), kind="trace_diagnostic", media_type=media, max_bytes=record_budget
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
                "attempt_deadline_seconds" if job_deadline == deadline else "page_deadline_seconds"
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
            reply = run(
                self._rules_request(source, document, attempt, profile, tuple(pages)),
                page=False,
            )
            if not isinstance(reply, RulesReply):
                raise WorkerError("invalid_worker_response")
            mapped = reply.result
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
            mapping_artifact = store(mapped.model_dump_json().encode())
            if not mapped.mapped or mapped.proposal is None:
                reason = mapped.failure
                raise WorkerError(reason.code if reason else "invalid_worker_response")
            units = self._units(attempt, tuple(pages), mapped)
            for unit in units:
                self.journal.save_unit(unit.model_copy(update={"state": "pending"}))
                self.journal.save_unit(unit.model_copy(update={"state": "mapping"}))
                self.journal.save_unit(unit)
            trace.emit(stage, "succeeded", artifact_ids=(mapping_artifact.artifact_id,))
            stage = "candidate"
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
                resolver.resolve(ref)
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
                model_calls=(),
                mode="rules",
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
                self.journal, deadline, profile.limits.attempt_deadline_seconds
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
            timed_out = code != "attempt_interrupted" and time.monotonic() >= deadline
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
