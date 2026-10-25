"""Explicit live model pipeline; reuse observed pages, ownership and atomic publication."""

import time
from collections.abc import Callable
from dataclasses import replace
from typing import Any, Literal
from uuid import uuid4

from extraction_workbench.adapters.ollama import ModelError
from extraction_workbench.audit_gate import (
    AuditAuthorization,
    AuditGateError,
    audit_identity,
    verify_audit,
)
from extraction_workbench.config import OllamaSettings, ProcessingProfile
from extraction_workbench.contracts import (
    Artifact,
    Attempt,
    Document,
    Failure,
    MappingUnit,
    ModelCall,
    PageObservation,
    SourceObject,
    Usage,
    VersionIdentity,
    VersionManifest,
)
from extraction_workbench.document_llm import (
    PROMPT,
    QUOTE_POLICY,
    VERSION,
    freeze,
    interpret,
    prepare_input,
    source_data,
)
from extraction_workbench.mapping import RulesMappingResult
from extraction_workbench.pipeline import NativePipeline, RoutedPipeline, _manifest, _PageContext
from extraction_workbench.provider_contracts import encoded, sha
from extraction_workbench.tracing import build_manifest
from extraction_workbench.worker import DocumentLLMReply, DocumentLLMRequest, Reply, WorkerError


class LiveLLMPipeline(RoutedPipeline):
    pipeline_version = VERSION
    processing_mode: Literal["rules", "model"] = "model"

    def __init__(
        self,
        *args: Any,
        observation_profile: ProcessingProfile | None = None,
        preparer: Callable[..., dict[str, Any]] = prepare_input,
        audit: AuditAuthorization | None = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(*args, **kwargs)
        self.observation_profile, self.audit = observation_profile, audit
        self.preparer = preparer
        if (observation_profile is None) != (audit is None):
            raise ValueError("OCR profile and audit must be supplied together")

    def _preflight(self, profile: ProcessingProfile) -> None:
        if profile.mode != "model" or not isinstance(profile.model, OllamaSettings):
            raise WorkerError("invalid_model_request")
        if self.audit is not None and self.observation_profile is not None:
            try:
                verify_audit(self.audit, self.observation_profile)
            except AuditGateError:
                raise WorkerError("audit_gate_rejected") from None
            if (
                profile.ocr != self.observation_profile.ocr
                or profile.routing != self.observation_profile.routing
            ):
                raise WorkerError("invalid_ocr_configuration")
            # Render/acquisition budgets and conventions must match reviewed observation policy;
            # model context/output/call budgets are independently explicit in the model profile.
            for name in (
                "max_page_pixels",
                "max_pixel_side",
                "render_dpi",
                "max_page_characters",
                "max_page_regions",
                "max_page_tokens",
            ):
                if getattr(profile.limits, name) != getattr(self.observation_profile.limits, name):
                    raise WorkerError("invalid_ocr_configuration")

    def _finish_observation(self, context: _PageContext) -> PageObservation:
        if self.observation_profile is None:
            return NativePipeline._finish_observation(self, context)
        return super()._finish_observation(replace(context, profile=self.observation_profile))

    def _review_record(self) -> bytes | None:
        return self.audit.model_dump_json().encode() if self.audit else None

    def _version_manifest(self, profile: ProcessingProfile) -> VersionManifest:
        base = _manifest(profile, self.project_root, pipeline_version=self.pipeline_version)
        identities = tuple(
            v
            for v in base.identities
            if v.component not in {"manifest", "model", "prompt", "tokenizer"}
        )
        identities = tuple(
            v.model_copy(update={"version": VERSION + "/extract-owned-document-llm-worker-v1"})
            if v.component == "code"
            else v
            for v in identities
        )
        assert isinstance(profile.model, OllamaSettings)
        identities += (
            VersionIdentity(
                component="model",
                version=profile.model.model_tag,
                content_sha256=profile.model.model_digest,
            ),
            VersionIdentity(
                component="prompt",
                version=VERSION + "/" + QUOTE_POLICY,
                content_sha256=sha(PROMPT.read_bytes()),
            ),
            VersionIdentity(
                component="tokenizer",
                version=profile.model.tokenizer_version,
                content_sha256=sha(
                    encoded([a.model_dump(mode="json") for a in profile.model.assets])
                ),
            ),
        )
        if self.audit is not None:
            identities = tuple(v for v in identities if v.component != "ocr") + (
                audit_identity(self.audit),
            )
        return build_manifest(identities, mode="model", use_ocr=self.audit is not None)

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
        unit = freeze(attempt, pages)
        self.journal.save_unit(unit)
        unit = unit.model_copy(update={"state": "mapping"})
        self.journal.save_unit(unit)
        call: ModelCall | None = None
        request: Artifact | None = None
        prepared: dict[str, Any] = {}
        began = time.monotonic()
        try:
            prepared = self.preparer(profile, source_data(pages))
            request = store(encoded(prepared["request"]).encode(), kind="model_request")
            call_deadline = min(deadline, time.monotonic() + profile.limits.model_call_seconds)
            reply = run(
                DocumentLLMRequest(
                    operation="document_llm",
                    profile=profile,
                    evidence=source_data(pages),
                    deadline=call_deadline,
                ),
                page=False,
                page_deadline=call_deadline,
            )
            if not isinstance(reply, DocumentLLMReply):
                raise ModelError("invalid_model_worker_reply")
            raw = reply.result
            diagnostic = store(encoded(raw).encode(), kind="model_response")
            if "request" not in raw:
                raise ModelError(raw.get("error_code") or "invalid_model_worker_reply")
            if any(
                raw.get(k) != prepared[k] for k in ("request", "prompt_sha256", "schema_sha256")
            ):
                raise ModelError("invalid_model_worker_reply")
            assert isinstance(profile.model, OllamaSettings)
            code = raw.get("error_code")
            call = ModelCall(
                call_id=uuid4(),
                unit_id=unit.unit_id,
                call_number=1,
                unit_input_sha256=unit.input_sha256,
                model_sha256=profile.model.model_digest,
                prompt_sha256=raw["prompt_sha256"],
                schema_sha256=raw["schema_sha256"],
                request_artifact_id=request.artifact_id,
                response_artifact_id=diagnostic.artifact_id,
                usage=Usage.model_validate(raw["usage"]),
                duration=raw["duration"],
                finish_reason=raw.get("finish_reason"),
                error=self._failure(code, attempt) if code else None,
                validation_error_kind=None,
            )
            if code is not None:
                self.journal.record_call(call)
                raise ModelError(code)
            try:
                result = interpret(
                    raw["response"], source, document, attempt, pages, profile, unit, call
                )
            except (ModelError, ValueError) as error:
                code = error.code if isinstance(error, ModelError) else "invalid_model_output"
                call = call.model_copy(
                    update={
                        "error": self._failure(code, attempt),
                        "validation_error_kind": "invalid_evidence"
                        if code == "invalid_evidence"
                        else "schema"
                        if code == "invalid_model_output"
                        else "semantic",
                    }
                )
                self.journal.record_call(call)
                raise ModelError(code) from None
            self.journal.record_call(call)
            unit = unit.model_copy(update={"state": "mapped"})
            self.journal.save_unit(unit)
            return result, (unit,), (call,)
        except (ModelError, WorkerError) as error:
            failure = self._failure(str(error), attempt)
            if call is None and request is not None:
                assert isinstance(profile.model, OllamaSettings)
                self.journal.record_call(
                    ModelCall(
                        call_id=uuid4(),
                        unit_id=unit.unit_id,
                        call_number=1,
                        unit_input_sha256=unit.input_sha256,
                        model_sha256=profile.model.model_digest,
                        prompt_sha256=prepared["prompt_sha256"],
                        schema_sha256=prepared["schema_sha256"],
                        request_artifact_id=request.artifact_id,
                        response_artifact_id=None,
                        usage=Usage(input_tokens=None, output_tokens=None),
                        duration=time.monotonic() - began,
                        finish_reason=None,
                        error=failure,
                        validation_error_kind=None,
                    )
                )
            self.journal.save_unit(unit.model_copy(update={"state": "failed", "error": failure}))
            raise WorkerError(failure.code) from None

    @staticmethod
    def _failure(code: str, attempt: Attempt) -> Failure:
        return Failure(
            code=code,
            message="Local LLM extraction failed; inspect retained model diagnostics.",
            stage="mapping",
            document_id=attempt.document_id,
            attempt_id=attempt.attempt_id,
            page_number=None,
            unit_id=None,
            limit_name=None,
            configured_limit=None,
            observed_value=None,
            retryable=False,
        )
