"""Private bounded JSON jobs in owned POSIX processes; never document-selected code.

The parent closes its lock descriptor without LOCK_UN: surviving inherited descriptors must
retain ownership. Temporary transport files are private/unlinked and are not durable artifacts.
"""

import base64
import fcntl
import hashlib
import math
import os
import resource
import signal
import stat
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from threading import Event
from typing import Annotated, Any, Literal, Self
from uuid import UUID

from pydantic import Field, TypeAdapter

from extraction_workbench.adapters.pdf import NativeCapture, ObservationError, observe_page
from extraction_workbench.audit_gate import AuditAuthorization, AuditGateError
from extraction_workbench.config import ProcessingProfile
from extraction_workbench.contracts import (
    Attempt,
    Document,
    PageNumber,
    PageObservation,
    SourceObject,
    StrictRecord,
)
from extraction_workbench.mapping import RulesMapper, RulesMappingError, RulesMappingResult

WORKER_VERSION = "extract-owned-worker-v1"
AUDITED_WORKER_VERSION = "extract-owned-audited-rules-worker-v1"
STACKED_WORKER_VERSION = "extract-owned-stacked-rules-worker-v1"
STACKED_OCR_WORKER_VERSION = "extract-owned-audited-stacked-worker-v1"
# Cleanup is separate from the processing deadline and bounded even after leader exit.
_TERM_GRACE_SECONDS = 0.2
_KILL_GRACE_SECONDS = 1.0


def _group_exists(pgid: int) -> bool:
    try:
        os.killpg(pgid, 0)
    except ProcessLookupError:
        return False
    except OSError:
        return True  # Inability to inspect is not proof that cleanup completed.
    return True


def _stop_owned_group(process: subprocess.Popen[bytes]) -> tuple[bool, bool]:
    """Signal only this new session's group; reap its leader and observe group disappearance.

    Grandchildren are reaped by their parent/OS, not by this supervisor. Escaped sessions and
    independent provider services are outside this group's ownership.
    """

    def complete() -> bool:
        return process.poll() is not None and not _group_exists(process.pid)

    if complete():
        return False, True
    for sig, allowance in (
        (signal.SIGTERM, _TERM_GRACE_SECONDS),
        (signal.SIGKILL, _KILL_GRACE_SECONDS),
    ):
        try:
            os.killpg(process.pid, sig)
        except ProcessLookupError:
            pass
        except OSError:
            pass  # Retain an explicit cleanup failure unless disappearance is observed.
        end = time.monotonic() + allowance
        while True:
            if complete():
                return True, True
            remaining = end - time.monotonic()
            if remaining <= 0:
                break
            time.sleep(min(remaining, 0.01))
    return True, False


class NativeRequest(StrictRecord):
    operation: Literal["native"]
    source: SourceObject
    profile: ProcessingProfile
    attempt_id: UUID
    observation_id: UUID
    page_number: PageNumber
    data_base64: str


class RulesRequest(StrictRecord):
    operation: Literal["rules"]
    source: SourceObject
    document: Document
    attempt: Attempt
    profile: ProcessingProfile
    observations: tuple[PageObservation, ...]


class StackedRulesRequest(StrictRecord):
    operation: Literal["stacked_rules"]
    native_layout: Literal["stacked-v1", "stacked-v2"] = "stacked-v1"
    source: SourceObject
    document: Document
    attempt: Attempt
    profile: ProcessingProfile
    observations: tuple[PageObservation, ...]


class AuditedRulesRequest(StrictRecord):
    operation: Literal["audited_rules"]
    source: SourceObject
    document: Document
    attempt: Attempt
    profile: ProcessingProfile
    observations: tuple[PageObservation, ...]
    audit: AuditAuthorization


class AuditedStackedRulesRequest(AuditedRulesRequest):
    operation: Literal["audited_stacked_rules"]  # type: ignore[assignment]
    native_layout: Literal["stacked-v1", "stacked-v2"] = "stacked-v1"


class DocumentLLMRequest(StrictRecord):
    operation: Literal["document_llm"]
    profile: ProcessingProfile
    evidence: list[dict[str, Any]]
    deadline: float


class DocumentLLMReply(StrictRecord):
    kind: Literal["document_llm"]
    result: dict[str, Any]


class NativeReply(StrictRecord):
    kind: Literal["native"]
    acquisition_id: UUID
    observation: PageObservation
    capture: NativeCapture
    preview_base64: str


class RulesReply(StrictRecord):
    kind: Literal["rules"]
    result: RulesMappingResult


class ErrorReply(StrictRecord):
    kind: Literal["error"]
    code: Literal[
        "worker_failed",
        "invalid_worker_request",
        "response_limit_exceeded",
        "corrupt_document",
        "unsupported_media",
        "encrypted_document",
        "page_limit_exceeded",
        "pixel_limit_exceeded",
        "observation_limit_exceeded",
        "invalid_geometry",
        "no_usable_text",
    ]
    limit_name: str | None
    configured_limit: int | None
    observed_value: int | None


Request = (
    NativeRequest
    | RulesRequest
    | AuditedRulesRequest
    | StackedRulesRequest
    | AuditedStackedRulesRequest
    | DocumentLLMRequest
)
Reply = NativeReply | RulesReply | ErrorReply | DocumentLLMReply
# Pydantic accepts discriminated Annotated unions at runtime; its static constructor is narrower.
_REQUEST: TypeAdapter[Request] = TypeAdapter(Annotated[Request, Field(discriminator="operation")])  # type: ignore[arg-type]
_REPLY: TypeAdapter[Reply] = TypeAdapter(Annotated[Reply, Field(discriminator="kind")])  # type: ignore[arg-type]


class WorkerReceipt(StrictRecord):
    pid: int
    returncode: int | None
    elapsed_seconds: float
    output_bytes: int
    terminated: bool
    reaped: bool


class WorkerError(ValueError):
    def __init__(
        self,
        code: str,
        *,
        receipt: WorkerReceipt | None = None,
        limit_name: str | None = None,
        configured_limit: float | int | None = None,
        observed_value: float | int | None = None,
    ) -> None:
        super().__init__(code)
        self.receipt, self.limit_name = receipt, limit_name
        self.configured_limit, self.observed_value = configured_limit, observed_value


class OwnershipLock:
    """One stable regular inode, opened only at a trusted operator location."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self._fd: int | None = None

    @property
    def descriptor(self) -> int:
        if self._fd is None:
            raise WorkerError("invalid_lock")
        return self._fd

    def __enter__(self) -> Self:
        if self._fd is not None or not self.path.is_absolute() or ".." in self.path.parts:
            raise WorkerError("invalid_lock")
        fd = -1
        try:
            fd = os.open(self.path, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
            info = os.fstat(fd)
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                raise WorkerError("invalid_lock")
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            current = self.path.stat(follow_symlinks=False)
            if (current.st_dev, current.st_ino) != (info.st_dev, info.st_ino):
                raise WorkerError("invalid_lock")
            self._fd = fd
            return self
        except BlockingIOError:
            if fd >= 0:
                os.close(fd)
            raise WorkerError("processing_busy") from None
        except (OSError, ValueError):
            if fd >= 0:
                os.close(fd)
            raise WorkerError("invalid_lock") from None

    def __exit__(self, *args: object) -> None:
        if self._fd is not None:
            os.close(self._fd)  # never LOCK_UN: it would unlock inherited open-file ownership
            self._fd = None


def require_owned_lock(descriptor: int) -> None:
    """Reassert a trusted inherited owner; never close/unlock or resolve a document path."""
    try:
        if type(descriptor) is not int or descriptor < 3:
            raise WorkerError("invalid_lock")
        info = os.fstat(descriptor)
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise WorkerError("invalid_lock")
        fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        raise WorkerError("invalid_lock") from None


class OwnedWorker:
    """No shell, pipes, callbacks or arbitrary operation in the production worker protocol."""

    def _command(self, arguments: tuple[str, ...]) -> tuple[str, ...]:
        return (sys.executable, "-m", "extraction_workbench.worker", *arguments)

    def run(
        self,
        request: Request,
        *,
        lock_fd: int,
        deadline: float,
        limit_name: str,
        configured_limit: float,
        max_input_bytes: int,
        max_output_bytes: int,
        cancelled: Event | None = None,
    ) -> tuple[Reply, WorkerReceipt]:
        if (
            not math.isfinite(deadline)
            or not math.isfinite(configured_limit)
            or configured_limit <= 0
            or type(max_input_bytes) is not int
            or max_input_bytes < 1
            or type(max_output_bytes) is not int
            or max_output_bytes < 1
        ):
            raise WorkerError("invalid_worker_request")
        payload = _REQUEST.validate_python(request).model_dump_json().encode()
        if len(payload) > max_input_bytes:
            raise WorkerError(
                "response_limit_exceeded",
                limit_name="worker_input_bytes",
                configured_limit=max_input_bytes,
                observed_value=len(payload),
            )
        start = time.monotonic()
        if cancelled is not None and cancelled.is_set():
            raise WorkerError("attempt_interrupted")
        if start >= deadline:
            raise WorkerError(
                "stage_timeout",
                limit_name=limit_name,
                configured_limit=configured_limit,
                observed_value=configured_limit + max(0.0, time.monotonic() - deadline),
            )
        with tempfile.TemporaryFile() as incoming, tempfile.TemporaryFile() as outgoing:
            incoming.write(payload)
            incoming.flush()
            incoming.seek(0)
            arguments = tuple(
                map(
                    str,
                    (
                        lock_fd,
                        incoming.fileno(),
                        outgoing.fileno(),
                        max_input_bytes,
                        max_output_bytes,
                    ),
                )
            )
            try:
                process = subprocess.Popen(
                    self._command(arguments),
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    close_fds=True,
                    pass_fds=(lock_fd, incoming.fileno(), outgoing.fileno()),
                    start_new_session=True,
                )
            except OSError:
                raise WorkerError("worker_start_failed") from None
            reason = None
            terminated = False
            try:
                while process.poll() is None:
                    if cancelled is not None and cancelled.is_set():
                        reason = "attempt_interrupted"
                        break
                    if os.fstat(outgoing.fileno()).st_size > max_output_bytes:
                        reason = "response_limit_exceeded"
                        break
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        reason = "stage_timeout"
                        break
                    try:
                        process.wait(timeout=min(remaining, 0.05))
                    except subprocess.TimeoutExpired:
                        pass
            finally:
                terminated, cleaned = _stop_owned_group(process)
                if not cleaned:
                    reason = "worker_cleanup_failed"
                elif terminated and reason is None:
                    reason = "worker_failed"  # Leader exit with live descendants is not success.
            count = os.fstat(outgoing.fileno()).st_size
            receipt = WorkerReceipt(
                pid=process.pid,
                returncode=process.poll(),
                elapsed_seconds=time.monotonic() - start,
                output_bytes=count,
                terminated=terminated,
                reaped=process.returncode is not None,
            )
            if count > max_output_bytes:
                if reason != "worker_cleanup_failed":
                    reason = "response_limit_exceeded"
            if reason == "worker_cleanup_failed":
                raise WorkerError(reason, receipt=receipt)
            if reason == "attempt_interrupted":
                raise WorkerError(reason, receipt=receipt)
            if reason:
                raise WorkerError(
                    reason,
                    receipt=receipt,
                    limit_name=limit_name if reason == "stage_timeout" else "worker_output_bytes",
                    configured_limit=configured_limit
                    if reason == "stage_timeout"
                    else max_output_bytes,
                    observed_value=(configured_limit + max(0.0, time.monotonic() - deadline))
                    if reason == "stage_timeout"
                    else count,
                )
            if process.returncode != 0:
                raise WorkerError("worker_failed", receipt=receipt)
            outgoing.seek(0)
            try:
                reply = _REPLY.validate_json(outgoing.read(max_output_bytes + 1))
            except (ValueError, TypeError):
                raise WorkerError("invalid_worker_response", receipt=receipt) from None
            if cancelled is not None and cancelled.is_set():
                raise WorkerError("attempt_interrupted", receipt=receipt)
            if time.monotonic() >= deadline:
                raise WorkerError(
                    "stage_timeout",
                    receipt=receipt,
                    limit_name=limit_name,
                    configured_limit=configured_limit,
                    observed_value=configured_limit + max(0.0, time.monotonic() - deadline),
                )
            return reply, receipt


def _execute(request: Request) -> Reply:
    if isinstance(request, DocumentLLMRequest):
        from extraction_workbench.document_llm import generate

        return DocumentLLMReply(
            kind="document_llm",
            result=generate(request.profile, request.evidence, request.deadline),
        )
    if isinstance(request, StackedRulesRequest):
        return RulesReply(
            kind="rules",
            result=RulesMapper(request.profile, native_layout=request.native_layout).map(
                request.source, request.document, request.attempt, request.observations
            ),
        )
    if isinstance(request, AuditedRulesRequest):
        try:
            audited_result = RulesMapper(
                request.profile,
                audit=request.audit,
                native_layout=request.native_layout
                if isinstance(request, AuditedStackedRulesRequest)
                else "legacy",
            ).map(request.source, request.document, request.attempt, request.observations)
        except (AuditGateError, RulesMappingError):
            raise WorkerError("invalid_worker_request") from None
        return RulesReply(kind="rules", result=audited_result)
    if isinstance(request, RulesRequest):
        return RulesReply(
            kind="rules",
            result=RulesMapper(request.profile).map(
                request.source, request.document, request.attempt, request.observations
            ),
        )
    data = base64.b64decode(request.data_base64, validate=True)
    if (
        len(data) != request.source.byte_count
        or len(data) > request.profile.limits.max_upload_bytes
        or hashlib.sha256(data).hexdigest() != request.source.content_sha256
    ):
        raise WorkerError("invalid_worker_request")
    result = observe_page(
        data,
        page_number=request.page_number,
        attempt_id=request.attempt_id,
        source_artifact_id=request.source.artifact_id,
        limits=request.profile.limits,
    )
    original_id = result.observation.observation_id
    # Acquisition mints an ephemeral ID; host assigned the durable pending-page identity earlier.
    observation = PageObservation.model_validate(
        {
            **result.observation.model_dump(),
            "observation_id": request.observation_id,
            "regions": tuple(
                r.model_copy(update={"observation_id": request.observation_id})
                for r in result.observation.regions
            ),
        }
    )
    capture = NativeCapture.model_validate(
        {**result.capture.model_dump(), "observation_id": request.observation_id}
    )
    return NativeReply(
        kind="native",
        acquisition_id=original_id,
        observation=observation,
        capture=capture,
        preview_base64=base64.b64encode(result.preview_png).decode("ascii"),
    )


def _main() -> int:
    try:
        lock_fd, input_fd, output_fd, input_limit, output_limit = map(int, sys.argv[1:])
        if min(input_limit, output_limit) < 1:
            return 2
        # Reassert the same inherited open-file description, never an unrelated path/inode.
        fcntl.flock(lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        resource.setrlimit(resource.RLIMIT_FSIZE, (output_limit, output_limit))
        if os.fstat(input_fd).st_size > input_limit:
            return 2
        with os.fdopen(os.dup(input_fd), "rb") as stream:
            request = _REQUEST.validate_json(stream.read(input_limit + 1))
        try:
            reply = _execute(request)
        except ObservationError as error:
            try:
                reply = ErrorReply.model_validate(
                    dict(
                        kind="error",
                        code=error.code,
                        limit_name=error.limit_name,
                        configured_limit=error.configured_limit,
                        observed_value=error.observed_value,
                    )
                )
            except ValueError:
                reply = ErrorReply(
                    kind="error",
                    code="worker_failed",
                    limit_name=None,
                    configured_limit=None,
                    observed_value=None,
                )
        except Exception:
            reply = ErrorReply(
                kind="error",
                code="worker_failed",
                limit_name=None,
                configured_limit=None,
                observed_value=None,
            )
        payload = reply.model_dump_json().encode()
        if len(payload) > output_limit:
            payload = (
                ErrorReply(
                    kind="error",
                    code="response_limit_exceeded",
                    limit_name="worker_output_bytes",
                    configured_limit=output_limit,
                    observed_value=len(payload),
                )
                .model_dump_json()
                .encode()
            )
        if len(payload) > output_limit:
            return 2
        with os.fdopen(os.dup(output_fd), "wb") as stream:
            stream.write(payload)
        return 0
    except Exception:
        return 2


if __name__ == "__main__":
    raise SystemExit(_main())
