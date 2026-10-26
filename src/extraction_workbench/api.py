"""Local transport and shared operator services. No schema creation or provider acquisition.

Only trusted factory/CLI configuration supplies paths. HTTP uses associated identities and
allowlisted immutable profiles. The preview presents proposals without approval actions.
"""

import hashlib
import hmac
import json
import os
import re
import secrets
import sqlite3
import threading
from collections.abc import AsyncGenerator, AsyncIterator, Awaitable, Callable, Iterable, Iterator
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal, Self
from uuid import UUID

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse, Response
from jinja2 import Environment, FileSystemLoader, StrictUndefined, select_autoescape
from pydantic import ValidationError
from sqlalchemy import text
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import UploadFile
from starlette.exceptions import HTTPException
from starlette.formparsers import MultiPartException, MultiPartParser

from extraction_workbench.artifacts import ArtifactError, ArtifactStore
from extraction_workbench.config import (
    ConfigurationError,
    Conventions,
    ProcessingProfile,
    canonical_sha256,
)
from extraction_workbench.contracts import (
    Attempt,
    CandidateExtraction,
    CurrencySupport,
    Failure,
    MappingUnit,
    ModelCall,
    NonemptyText,
    PageObservation,
    Sha256,
    StrictRecord,
)
from extraction_workbench.evidence import EvidenceResolver
from extraction_workbench.ingestion import Ingester, IngestionError, IngestionResult
from extraction_workbench.llm_pipeline import LiveLLMPipeline
from extraction_workbench.pipeline import (
    AuditedStackedRoutedPipeline,
    NativePipeline,
    PipelineError,
    PipelineRun,
    RobustAuditedRoutedPipeline,
)
from extraction_workbench.storage import Journal, JournalError, journal_engine

ROOT = Path(__file__).resolve().parents[2]
FLAGS = {"proposal_only": True, "approval_available": False}


class ServiceError(ValueError):
    def __init__(self, failure: Failure, status: int = 503, exit_code: int = 1) -> None:
        self.failure, self.status, self.exit_code = failure, status, exit_code
        super().__init__(failure.code)


def fail(
    code: str,
    *,
    status: int = 503,
    exit_code: int = 1,
    document_id: UUID | None = None,
    attempt_id: UUID | None = None,
    stage: str = "interface",
    limit_name: str | None = None,
    configured_limit: int | float | None = None,
    observed_value: int | float | None = None,
) -> ServiceError:
    return ServiceError(
        Failure(
            code=code,
            message="Operation did not complete; inspect the safe code and retained identities.",
            stage=stage,
            document_id=document_id,
            attempt_id=attempt_id,
            page_number=None,
            unit_id=None,
            limit_name=limit_name,
            configured_limit=configured_limit,
            observed_value=observed_value,
            retryable=False,
        ),
        status,
        exit_code,
    )


def safe_error(error: Exception) -> ServiceError:
    if isinstance(error, ServiceError):
        return error
    if isinstance(error, (ConfigurationError, ValidationError)):
        return fail("invalid_configuration", status=422, exit_code=2)
    if isinstance(error, IngestionError):
        status = (
            413
            if error.code in {"upload_too_large", "page_limit_exceeded", "pixel_limit_exceeded"}
            else (
                415
                if error.code == "unsupported_media"
                else 422
                if error.code
                in {
                    "corrupt_document",
                    "encrypted_document",
                    "empty_upload",
                    "invalid_upload_metadata",
                    "invalid_upload_stream",
                    "unclassifiable_document",
                }
                else 503
            )
        )
        return fail(
            error.code,
            status=status,
            document_id=error.document_id,
            stage="ingest",
            limit_name=error.limit_name,
            configured_limit=error.configured_limit,
            observed_value=error.observed_value,
        )
    if isinstance(error, PipelineError):
        code = str(error)
        status = (
            409
            if code == "processing_busy"
            else 404
            if code == "unknown_document"
            else (422 if code in {"invalid_retry", "invalid_pipeline_request"} else 503)
        )
        return fail(
            code,
            status=status,
            exit_code=4 if status == 409 else 2 if status == 422 else 1,
            attempt_id=error.attempt_id,
            stage="attempt",
        )
    if isinstance(error, ArtifactError):
        return fail(str(error), stage="artifacts")
    if isinstance(error, JournalError):
        return fail(error.code, stage="journal")
    return fail("operation_failed")


class AttemptRequest(StrictRecord):
    profile_id: str
    number_convention: Literal["unambiguous_only", "decimal_point", "decimal_comma"] | None = None
    date_convention: Literal["unambiguous_only", "ymd", "dmy", "mdy"] | None = None
    currencies: tuple[CurrencySupport, ...] | None = None
    retry_of_attempt_id: UUID | None = None


@dataclass
class _Job:
    signal: threading.Event = field(default_factory=threading.Event)
    cancelled: threading.Event = field(default_factory=threading.Event)
    done: threading.Event = field(default_factory=threading.Event)
    attempt: Attempt | None = None
    error: ServiceError | None = None
    thread: threading.Thread | None = None


class Workbench:
    """Shared services on an explicitly existing migrated journal and private artifact store."""

    def __init__(
        self,
        database: Path,
        artifact_root: Path,
        profiles: tuple[ProcessingProfile, ...],
        *,
        project_root: Path = ROOT,
    ) -> None:
        self.database, self.artifact_root = database.resolve(), artifact_root.resolve()
        if not profiles or len({p.profile_id for p in profiles}) != len(profiles):
            raise fail("invalid_configuration", status=422, exit_code=2)
        self.profiles = {p.profile_id: ProcessingProfile.model_validate(p) for p in profiles}
        self.default_profile = profiles[0]
        try:
            # mode=ro is essential: sqlite3.connect(path) would create an absent database.
            connection = sqlite3.connect(self.database.as_uri() + "?mode=ro", uri=True)
            try:
                revision = connection.execute("SELECT version_num FROM alembic_version").fetchall()
                if revision != [("0001_extract_journal",)]:
                    raise ValueError
            finally:
                connection.close()
            self.files = ArtifactStore(self.artifact_root, create=False)
        except (OSError, sqlite3.Error, ValueError):
            raise fail("runtime_storage_unavailable", exit_code=3) from None
        self.journal = Journal(journal_engine(self.database))
        self.pipeline = NativePipeline(self.journal, self.files, project_root=project_root)
        self._mutex = threading.Lock()
        self._job: _Job | None = None
        self._closing = False

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *args: object) -> None:
        self.close()

    def stop(self) -> None:
        with self._mutex:
            self._closing = True
            job = self._job
            if job is not None:
                job.cancelled.set()
        if job is not None and job.thread is not None:
            job.thread.join(timeout=self.default_profile.limits.attempt_deadline_seconds + 2)
            if job.thread.is_alive():
                raise fail(
                    "shutdown_incomplete",
                    attempt_id=job.attempt.attempt_id if job.attempt else None,
                )

    def close(self) -> None:
        self.stop()
        self.files.__exit__(None, None, None)
        self.journal.engine.dispose()

    def ingest(self, chunks: Iterable[bytes], filename: str) -> IngestionResult:
        try:
            return Ingester(self.files, self.journal, self.default_profile.limits).ingest(
                chunks, original_filename=filename
            )
        except Exception as error:
            raise safe_error(error) from None

    def profile(self, request: AttemptRequest) -> ProcessingProfile:
        selected = self.profiles.get(request.profile_id)
        if selected is None:
            raise fail("unknown_profile", status=422, exit_code=2)
        if selected.mode != self.pipeline.processing_mode:
            raise fail("provider_unavailable", exit_code=3)
        values = selected.conventions.model_dump(mode="json")
        for key in ("number_convention", "date_convention", "currencies"):
            value = request.model_dump(mode="json")[key]
            if value is not None:
                values[key] = value
        try:
            conventions = Conventions.model_validate_json(json.dumps(values))
            return ProcessingProfile.model_validate(
                {**selected.model_dump(), "conventions": conventions}
            )
        except (ValueError, TypeError):
            raise fail("invalid_conventions", status=422, exit_code=2) from None

    def process(
        self,
        document_id: UUID,
        profile: ProcessingProfile,
        *,
        retry_of_attempt_id: UUID | None = None,
        on_started: Callable[[Attempt], None] | None = None,
        cancelled: threading.Event | None = None,
    ) -> PipelineRun:
        if profile.mode != self.pipeline.processing_mode:
            raise fail("provider_unavailable", exit_code=3)
        try:
            return self.pipeline.process(
                document_id,
                profile,
                retry_of_attempt_id=retry_of_attempt_id,
                on_started=on_started,
                cancelled=cancelled,
            )
        except Exception as error:
            raise safe_error(error) from None

    def start(self, document_id: UUID, request: AttemptRequest) -> Attempt:
        profile = self.profile(request)
        with self._mutex:
            if self._closing:
                raise fail("server_stopping")
            if self._job is not None and not self._job.done.is_set():
                raise fail("processing_busy", status=409, exit_code=4)
            job = _Job()
            self._job = job

            def started(attempt: Attempt) -> None:
                job.attempt = attempt
                job.signal.set()

            def execute() -> None:
                try:
                    self.process(
                        document_id,
                        profile,
                        retry_of_attempt_id=request.retry_of_attempt_id,
                        on_started=started,
                        cancelled=job.cancelled,
                    )
                except Exception as error:
                    job.error = safe_error(error)
                finally:
                    job.done.set()
                    job.signal.set()

            job.thread = threading.Thread(target=execute, name="extract-attempt", daemon=False)
            job.thread.start()
        if not job.signal.wait(profile.limits.attempt_deadline_seconds):
            job.cancelled.set()
            raise fail("attempt_start_timeout")
        # A recorded attempt always wins over a subsequent failure: clients inspect its outcome.
        if job.attempt is not None:
            return job.attempt
        raise job.error or fail("attempt_start_failed")

    def document(self, identity: UUID) -> dict[str, Any]:
        document = self.journal.get_document(identity)
        if document is None:
            raise fail("unknown_document", status=404, document_id=identity)
        source = self.journal.get_source(document.source_sha256)
        if source is None:
            raise fail("journal_read_failed")
        return {
            **FLAGS,
            "document": document.model_dump(mode="json"),
            "source": source.model_dump(mode="json"),
            "attempts": [a.model_dump(mode="json") for a in self.journal.history(identity)],
        }

    def pages(self, identity: UUID) -> tuple[PageObservation, ...]:
        with self.journal.engine.connect() as connection:
            rows = connection.execute(
                text(
                    "SELECT record FROM page_observations WHERE attempt_id=:id ORDER BY page_number"
                ),
                {"id": str(identity)},
            )
            records: tuple[str, ...] = tuple(rows.scalars())
            return tuple(PageObservation.model_validate_json(row) for row in records)

    def inspect_attempt(self, identity: UUID) -> dict[str, Any]:
        attempt = self.journal.get_attempt(identity)
        if attempt is None:
            raise fail("unknown_attempt", status=404, attempt_id=identity)
        candidate_record = self.journal.get_candidate(identity)
        candidate = None
        if candidate_record is not None:
            # Publication commits candidate/success together. The first attempt read may
            # predate that commit; a terminal record is immutable once it is visible.
            attempt = self.journal.get_attempt(identity)
            if attempt is None or attempt.state != "succeeded":
                raise fail("invalid_saved_candidate", attempt_id=identity)
            candidate = CandidateExtraction.model_validate_json(
                self.files.read_bytes(
                    candidate_record.candidate_artifact_id,
                    lookup=lambda key: self.journal.artifact_for_attempt(identity, key),
                    max_bytes=1_000_000_000,
                )
            )
            if candidate.attempt_id != identity or candidate.document_id != attempt.document_id:
                raise fail("invalid_saved_candidate", attempt_id=identity)
        with self.journal.engine.connect() as connection:
            unit_records: tuple[str, ...] = tuple(
                connection.execute(
                    text("SELECT record FROM mapping_units WHERE attempt_id=:id ORDER BY rowid"),
                    {"id": str(identity)},
                ).scalars()
            )
            units = tuple(MappingUnit.model_validate_json(row) for row in unit_records)
            call_records: tuple[str, ...] = tuple(
                connection.execute(
                    text("SELECT record FROM model_calls WHERE attempt_id=:id ORDER BY rowid"),
                    {"id": str(identity)},
                ).scalars()
            )
            artifacts: tuple[str, ...] = tuple(
                connection.execute(
                    text(
                        "SELECT artifact_id FROM attempt_artifacts "
                        "WHERE attempt_id=:id ORDER BY rowid"
                    ),
                    {"id": str(identity)},
                ).scalars()
            )
        refs = (
            {canonical_sha256(ref): ref.model_dump(mode="json") for ref in candidate.all_evidence()}
            if candidate
            else {}
        )
        return {
            **FLAGS,
            "attempt": attempt.model_dump(mode="json"),
            "pages": [p.model_dump(mode="json") for p in self.pages(identity)],
            "units": [u.model_dump(mode="json") for u in units],
            "model_calls": [
                ModelCall.model_validate_json(r).model_dump(mode="json") for r in call_records
            ],
            "candidate": candidate.model_dump(mode="json") if candidate else None,
            "evidence_references": refs,
            "artifact_ids": artifacts,
            "events": [e.model_dump(mode="json") for e in self.journal.events(identity)],
            "execution_error": self._job.error.failure.model_dump(mode="json")
            if self._job is not None
            and self._job.done.is_set()
            and self._job.error is not None
            and self._job.error.failure.attempt_id == identity
            else None,
        }

    def preview(self, identity: UUID, page_number: int) -> tuple[bytes, PageObservation]:
        if self.journal.get_attempt(identity) is None:
            raise fail("unknown_attempt", status=404, attempt_id=identity)
        for page in self.pages(identity):
            if page.page_number != page_number or page.geometry is None:
                continue
            for key in page.source_artifact_ids:
                record = self.journal.artifact_for_attempt(identity, key)
                if record is not None and record.media_type == "image/png":
                    return self.files.read_bytes(
                        key,
                        lookup=lambda item: self.journal.artifact_for_attempt(identity, item),
                        max_bytes=8 * page.geometry.bitmap_width * page.geometry.bitmap_height
                        + 65536,
                    ), page
        raise fail("preview_unavailable", status=404, attempt_id=identity)

    def evidence(self, identity: UUID, reference_id: str) -> dict[str, Any]:
        if not re.fullmatch("[a-f0-9]{64}", reference_id):
            raise fail("invalid_reference", status=422, attempt_id=identity)
        snapshot = self.inspect_attempt(identity)
        attempt = self.journal.get_attempt(identity)
        assert attempt is not None
        document = self.journal.get_document(attempt.document_id)
        assert document is not None
        source = self.journal.get_source(document.source_sha256)
        assert source is not None
        if snapshot["candidate"] is None:
            raise fail("unknown_reference", status=404, attempt_id=identity)
        candidate = CandidateExtraction.model_validate_json(json.dumps(snapshot["candidate"]))
        ref = next(
            (r for r in candidate.all_evidence() if canonical_sha256(r) == reference_id), None
        )
        if ref is None:
            raise fail("unknown_reference", status=404, attempt_id=identity)
        resolver = EvidenceResolver(source, document, attempt, self.pages(identity))
        if ref.unit_id is None:
            resolved = resolver.resolve(ref)
        else:
            from extraction_workbench.document_llm import resolve_document_reference

            unit = next(
                MappingUnit.model_validate_json(json.dumps(u))
                for u in snapshot["units"]
                if u["unit_id"] == str(ref.unit_id)
            )
            with self.journal.engine.connect() as connection:
                record: str = connection.execute(
                    text("SELECT record FROM model_calls WHERE call_id=:id"),
                    {"id": str(ref.call_id)},
                ).scalar_one()
            call = ModelCall.model_validate_json(record)
            roles = {role for role, refs in candidate.mapping_fields() if ref in refs}
            role = next(iter(roles), unit.expected_roles[0])
            resolved = (
                resolve_document_reference(resolver, ref, unit, call, role)
                if unit.kind == "document"
                else resolver.resolve_model(ref, unit=unit, call=call, role=role)
            )
        return {**FLAGS, "reference_id": reference_id, **resolved.model_dump(mode="json")}


async def bounded_stream(request: Request, maximum: int) -> AsyncGenerator[bytes, None]:
    count = 0
    async for chunk in request.stream():
        count += len(chunk)
        if count > maximum:
            raise fail(
                "upload_too_large",
                status=413,
                stage="transport",
                limit_name="http_body_bytes",
                configured_limit=maximum,
                observed_value=count,
            )
        yield chunk


_HEADER_FIELDS = (
    ("vendor_name", "Vendor"),
    ("document_number", "Document number"),
    ("document_date", "Document date"),
    ("currency", "Currency"),
    ("printed_subtotal", "Printed subtotal"),
    ("printed_tax", "Printed tax"),
    ("printed_total", "Printed total"),
)
_ROW_FIELDS = (
    ("description", "Description"),
    ("quantity", "Quantity"),
    ("unit_price", "Unit price"),
    ("printed_line_total", "Printed line total"),
)


def preview_context(snapshot: dict[str, Any] | None, page_count: int) -> dict[str, Any]:
    """Presentation only. Never repairs records or publishes a candidate from partial pages."""
    attempt = snapshot["attempt"] if snapshot else None
    pages = snapshot["pages"] if snapshot else []
    units = snapshot["units"] if snapshot else []
    candidate = snapshot.get("candidate") if snapshot else None
    complete = bool(
        snapshot
        and attempt
        and attempt["state"] == "succeeded"
        and candidate
        and candidate["processing_outcome"] == "complete"
        and len(pages) == page_count
        and all(p["state"] == "observed" for p in pages)
        and units
        and all(u["state"] == "mapped" for u in units)
        and snapshot.get("proposal_only") is True
        and snapshot.get("approval_available") is False
    )
    outcome = (
        "Complete proposal"
        if complete
        else (
            "No attempt yet"
            if attempt is None
            else "Processing"
            if attempt["state"] in {"created", "running"}
            else "Incomplete"
        )
    )
    lookup = {
        json.dumps(ref, sort_keys=True): key
        for key, ref in (snapshot.get("evidence_references", {}) if snapshot else {}).items()
    }

    def item(role: str, label: str, value: dict[str, Any]) -> dict[str, Any]:
        refs = [
            {"key": lookup.get(json.dumps(ref, sort_keys=True)), "page": ref["page_number"]}
            for ref in value["evidence"]
        ]
        return {**value, "role": role, "label": label, "references": refs}

    candidate = candidate or {}
    fields = (
        [item(role, label, candidate[role]) for role, label in _HEADER_FIELDS] if complete else []
    )
    rows = (
        [
            {
                "row_id": row["row_id"],
                "source_order": row["source_order"],
                "page_numbers": row["page_numbers"],
                "fields": [item(role, label, row[role]) for role, label in _ROW_FIELDS],
            }
            for row in candidate["line_items"]
        ]
        if complete
        else []
    )
    return {
        "outcome": outcome,
        "complete": complete,
        "attempt": attempt,
        "pages": pages,
        "fields": fields,
        "rows": rows,
        "candidate": candidate if complete else None,
        "findings": candidate["findings"] if complete else [],
        "type_references": [
            {"key": lookup.get(json.dumps(ref, sort_keys=True)), "page": ref["page_number"]}
            for ref in candidate["document_type_evidence"]
        ]
        if complete
        else [],
        "execution_error": snapshot.get("execution_error") if snapshot else None,
    }


def create_app(service: Workbench, *, port: int = 8001, nonce: str | None = None) -> FastAPI:
    if type(port) is not int or not 1 <= port <= 65535:
        raise fail("invalid_port", exit_code=2)
    token = nonce if nonce is not None else secrets.token_urlsafe(32)
    authority = f"127.0.0.1:{port}"
    origin = "http://" + authority
    llm_enabled = isinstance(service.pipeline, LiveLLMPipeline)
    audited_ocr = (
        isinstance(service.pipeline, LiveLLMPipeline)
        and service.pipeline.observation_profile is not None
    ) or isinstance(service.pipeline, (AuditedStackedRoutedPipeline, RobustAuditedRoutedPipeline))

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        try:
            yield
        finally:
            await run_in_threadpool(service.stop)

    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)
    package = Path(__file__).resolve().parent
    templates = Environment(
        loader=FileSystemLoader(package / "templates"),
        autoescape=select_autoescape(("html",)),
        undefined=StrictUndefined,
    )

    @app.get("/", response_class=HTMLResponse)
    def index_page() -> HTMLResponse:
        return HTMLResponse(
            templates.get_template("index.html").render(
                limits=service.default_profile.limits,
                audited_ocr=audited_ocr,
                llm_enabled=llm_enabled,
            )
        )

    @app.get("/documents/{document_id}", response_class=HTMLResponse)
    def document_page(document_id: UUID, attempt: UUID | None = None) -> HTMLResponse:
        try:
            record = service.document(document_id)
            selected = attempt or (
                UUID(record["attempts"][-1]["attempt_id"]) if record["attempts"] else None
            )
            snapshot = service.inspect_attempt(selected) if selected else None
            if snapshot and snapshot["attempt"]["document_id"] != str(document_id):
                raise fail("unknown_attempt", status=404)
        except ServiceError as error:
            if error.status != 404:
                raise
            return HTMLResponse(
                templates.get_template("document.html").render(record=None), status_code=404
            )
        return HTMLResponse(
            templates.get_template("document.html").render(
                record=record,
                view=preview_context(snapshot, record["source"]["page_count"]),
                selected_id=str(selected) if selected else "",
                audited_ocr=audited_ocr,
                llm_enabled=llm_enabled,
            )
        )

    @app.get("/static/{asset_name}")
    def preview_asset(asset_name: str) -> Response:
        media = {"workbench.css": "text/css", "workbench.js": "application/javascript"}
        if asset_name not in media:
            raise fail("unknown_asset", status=404)
        return Response(
            (package / "static" / asset_name).read_bytes(), media_type=media[asset_name]
        )

    @app.middleware("http")
    async def protect(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        try:
            hosts = request.headers.getlist("host")
            origins = request.headers.getlist("origin")
            nonces = request.headers.getlist("x-workbench-nonce")
            if hosts != [authority] or (origins and origins != [origin]):
                raise fail("invalid_origin", status=403)
            if request.method not in {"GET", "HEAD", "OPTIONS"} and (
                len(nonces) != 1 or not hmac.compare_digest(nonces[0].encode(), token.encode())
            ):
                raise fail("invalid_write_nonce", status=403)
            response = await call_next(request)
        except Exception as error:
            safe = safe_error(error)
            response = JSONResponse(safe.failure.model_dump(mode="json"), status_code=safe.status)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Cache-Control"] = "no-store"
        response.headers["Content-Security-Policy"] = (
            "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; "
            "connect-src 'self'; base-uri 'none'; object-src 'none'; form-action 'self'; "
            "frame-ancestors 'none'"
        )
        return response

    @app.exception_handler(ServiceError)
    async def service_error(request: Request, error: ServiceError) -> JSONResponse:
        return JSONResponse(error.failure.model_dump(mode="json"), status_code=error.status)

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, error: RequestValidationError) -> JSONResponse:
        safe = fail("invalid_request", status=422, exit_code=2)
        return JSONResponse(safe.failure.model_dump(mode="json"), status_code=422)

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, error: HTTPException) -> JSONResponse:
        safe = fail(
            "unknown_route" if error.status_code == 404 else "unsupported_request",
            status=error.status_code,
        )
        return JSONResponse(safe.failure.model_dump(mode="json"), status_code=safe.status)

    @app.get("/health")
    def health() -> dict[str, bool]:
        return {"responsive": True}

    @app.get("/api/capabilities")
    def capabilities() -> dict[str, Any]:
        from extraction_workbench.cli import doctor_report

        return {
            **doctor_report(service.default_profile),
            **FLAGS,
            "session_nonce": token,
            "profiles": [p.redacted_summary() for p in service.profiles.values()],
            "processing_mode": "local-llm"
            if llm_enabled
            else "audited-native-and-ocr"
            if audited_ocr
            else "native-only",
            "llm_enabled": llm_enabled,
        }

    @app.post("/api/documents", status_code=201)
    async def ingest(request: Request) -> dict[str, Any]:
        limit = service.default_profile.limits.max_upload_bytes
        try:
            parser = MultiPartParser(
                request.headers,
                bounded_stream(request, limit + 65536),
                max_files=1,
                max_fields=0,
                max_part_size=limit,
            )
            form = await parser.parse()
            try:
                items = form.multi_items()
                if (
                    len(items) != 1
                    or items[0][0] != "file"
                    or not isinstance(items[0][1], UploadFile)
                ):
                    raise fail("invalid_upload_metadata", status=422)
                upload = items[0][1]

                def perform() -> IngestionResult:
                    def chunks() -> Iterator[bytes]:
                        while piece := upload.file.read(65536):
                            yield piece

                    return service.ingest(chunks(), upload.filename or "upload")

                return (await run_in_threadpool(perform)).model_dump(mode="json")
            finally:
                await form.close()
        except MultiPartException:
            raise fail("invalid_multipart", status=422) from None

    @app.post("/api/documents/{document_id}/attempts", status_code=202)
    async def start(document_id: UUID, request: Request) -> JSONResponse:
        body = b"".join([part async for part in bounded_stream(request, 16384)])
        if (
            request.headers.get("content-type", "").split(";")[0].strip().lower()
            != "application/json"
        ):
            raise fail("unsupported_request_media", status=415)
        try:
            selected = AttemptRequest.model_validate_json(body)
        except ValueError:
            raise fail("invalid_request", status=422, exit_code=2) from None
        attempt = await run_in_threadpool(service.start, document_id, selected)
        location = f"/api/attempts/{attempt.attempt_id}"
        return JSONResponse(
            {**FLAGS, "attempt_id": str(attempt.attempt_id), "polling_location": location},
            status_code=202,
            headers={"Location": location},
        )

    @app.get("/api/documents/{document_id}")
    def document(document_id: UUID) -> dict[str, Any]:
        return service.document(document_id)

    @app.get("/api/attempts/{attempt_id}")
    def attempt(attempt_id: UUID) -> dict[str, Any]:
        return service.inspect_attempt(attempt_id)

    @app.get("/api/attempts/{attempt_id}/pages/{page_number}/preview")
    def preview(attempt_id: UUID, page_number: int) -> Response:
        if not 1 <= page_number <= 10:
            raise fail("invalid_page", status=422)
        payload, page = service.preview(attempt_id, page_number)
        assert page.geometry is not None
        return Response(
            payload,
            media_type="image/png",
            headers={
                "X-Preview-Width": str(page.geometry.bitmap_width),
                "X-Preview-Height": str(page.geometry.bitmap_height),
            },
        )

    @app.get("/api/attempts/{attempt_id}/evidence/{reference_id}")
    def evidence(attempt_id: UUID, reference_id: str) -> dict[str, Any]:
        return service.evidence(attempt_id, reference_id)

    return app


class SavedEvaluationManifest(StrictRecord):
    version: Literal["extract-saved-eval-v1"]
    dataset_file_sha256: Sha256
    predictions_file_sha256: Sha256
    configuration_sha256: Sha256
    code_identity: NonemptyText
    mode: Literal["rules", "model", "simulated"]
    expected_errors: dict[str, str] = {}


def evaluate_saved(
    input_root: Path, output: Path, split: str, profile: ProcessingProfile
) -> tuple[dict[str, Any], int]:
    """Separate explicit operator context. Never called from extraction or an HTTP route.

    Bundle: manifest.json, dataset.json (ScoreDataset), predictions.json (SavedPrediction array),
    labels/<label_sha256>.json (ScoreDocument). All inputs are retained and verified; READY is last.
    Only this explicit command reads labels. Coding tests use independently fabricated bundles.
    """
    from uuid import uuid4

    from pydantic import TypeAdapter

    from extraction_workbench.evaluation import (
        SavedPrediction,
        ScoreDataset,
        ScoreDocument,
        ScoreIdentity,
        score,
    )

    maximum = 50_000_000

    def read(path: Path, expected: str | None = None) -> bytes:
        with path.open("rb") as stream:
            payload = stream.read(maximum + 1)
        if len(payload) > maximum:
            raise fail("evaluation_input_too_large", stage="evaluation")
        if expected is not None and hashlib.sha256(payload).hexdigest() != expected:
            raise fail("evaluation_hash_mismatch", stage="evaluation")
        return payload

    def encoded(value: Any) -> bytes:
        return json.dumps(
            value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
        ).encode()

    try:
        manifest = SavedEvaluationManifest.model_validate_json(read(input_root / "manifest.json"))
        if profile.configuration_sha256 != manifest.configuration_sha256 or (
            manifest.mode != "simulated" and profile.mode != manifest.mode
        ):
            raise fail("evaluation_profile_mismatch", exit_code=2, stage="evaluation")
        dataset = ScoreDataset.model_validate_json(
            read(input_root / "dataset.json", manifest.dataset_file_sha256)
        )
        predictions = TypeAdapter(tuple[SavedPrediction, ...]).validate_json(
            read(input_root / "predictions.json", manifest.predictions_file_sha256)
        )
        cases = {case.case_id: case for case in dataset.cases}
        if (
            hashlib.sha256(encoded([c.model_dump(mode="json") for c in dataset.cases])).hexdigest()
            != dataset.dataset_sha256
        ):
            raise fail("evaluation_dataset_identity_mismatch", stage="evaluation")
        for case in dataset.cases:
            label = ScoreDocument.model_validate_json(
                read(input_root / "labels" / f"{case.label_sha256}.json", case.label_sha256)
            )
            if label != case.expected:
                raise fail("evaluation_label_mismatch", stage="evaluation")
        seen: set[str] = set()
        for prediction in predictions:
            if prediction.case_id in seen or prediction.case_id not in cases:
                raise fail("evaluation_prediction_membership", stage="evaluation")
            seen.add(prediction.case_id)
            if (
                prediction.source_sha256,
                prediction.configuration_sha256,
                prediction.code_identity,
                prediction.mode,
            ) != (
                cases[prediction.case_id].source_sha256,
                manifest.configuration_sha256,
                manifest.code_identity,
                manifest.mode,
            ):
                raise fail("evaluation_prediction_identity_mismatch", stage="evaluation")
        chosen = tuple(c for c in dataset.cases if split == "dev" or c.smoke)
        if not chosen or split not in {"smoke", "dev"}:
            raise fail("invalid_evaluation_split", exit_code=2, stage="evaluation")
        selected_hash = hashlib.sha256(
            encoded([c.model_dump(mode="json") for c in chosen])
        ).hexdigest()
        selected = ScoreDataset(dataset_sha256=selected_hash, cases=chosen)
        identities = {c.case_id for c in chosen}
        run_id, report_id = uuid4(), uuid4()
        identity = ScoreIdentity(
            run_id=run_id,
            dataset_sha256=selected_hash,
            configuration_sha256=manifest.configuration_sha256,
            code_identity=manifest.code_identity,
            mode=manifest.mode,
            report_artifact_id=report_id,
            scorer_version="extract-scorer-v1",
            label_version="observable-labels-v1",
        )
        report = score(selected, tuple(p for p in predictions if p.case_id in identities), identity)
        if not set(manifest.expected_errors).issubset(cases):
            raise fail("evaluation_expected_error_membership", stage="evaluation")
        saved = {p.case_id: p for p in predictions}
        checks = []
        operation_exit = 0
        for case in chosen:
            outcome = saved.get(case.case_id)
            expected_error = manifest.expected_errors.get(case.case_id)
            if expected_error is not None:
                passed = bool(
                    outcome is not None
                    and outcome.state != "succeeded"
                    and outcome.error is not None
                    and outcome.error.code == expected_error
                )
                checks.append(
                    {"case_id": case.case_id, "expected_error": expected_error, "passed": passed}
                )
                if not passed:
                    operation_exit = max(operation_exit, 1)
            elif outcome is None or outcome.state != "succeeded":
                operation_exit = max(
                    operation_exit, 3 if outcome and outcome.state == "unavailable" else 1
                )
        output.mkdir(parents=True, exist_ok=False, mode=0o700)
        records = {
            "dataset.json": encoded(selected.model_dump(mode="json")),
            "predictions.json": encoded(
                [p.model_dump(mode="json") for p in predictions if p.case_id in identities]
            ),
            f"{report_id}.json": report.model_dump_json().encode(),
            "input-manifest.json": manifest.model_dump_json().encode(),
        }
        hashes = {}
        for name, payload in records.items():
            with (output / name).open("xb") as stream:
                stream.write(payload)
                stream.flush()
                os.fsync(stream.fileno())
            (output / name).chmod(0o400)
            hashes[name] = hashlib.sha256(payload).hexdigest()
        (output / "labels").mkdir(mode=0o700)
        for label_hash in sorted({case.label_sha256 for case in chosen}):
            payload = read(input_root / "labels" / f"{label_hash}.json", label_hash)
            name = f"labels/{label_hash}.json"
            with (output / name).open("xb") as stream:
                stream.write(payload)
                stream.flush()
                os.fsync(stream.fileno())
            (output / name).chmod(0o400)
            hashes[name] = label_hash
        receipt = {
            **FLAGS,
            "run_id": str(run_id),
            "report_artifact_id": str(report_id),
            "split": split,
            "input_dataset_sha256": dataset.dataset_sha256,
            "dataset_sha256": selected_hash,
            "files": hashes,
            "case_count": len(chosen),
            "quality_gate": report.quality_gate,
            "evaluation_exit_code": operation_exit,
            "scorer_exit_code": report.evaluation_exit_code,
            "expected_error_checks": checks,
        }
        with (output / "READY.json").open("xb") as stream:
            stream.write(encoded(receipt))
            stream.flush()
            os.fsync(stream.fileno())
        (output / "READY.json").chmod(0o400)
        for directory in (output / "labels", output):
            descriptor = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(descriptor)
            finally:
                os.close(descriptor)
        return receipt, operation_exit
    except ServiceError:
        raise
    except (OSError, ValueError, TypeError):
        raise fail("invalid_evaluation_bundle", exit_code=2, stage="evaluation") from None
