"""Explicit local-model compatibility boundary; no imports/acquisition/inference at startup.

The standalone probe owns its helpers and synthetic inputs. It never selects application
mapping, rewrites baseline artifacts, installs a model, or kills the independent Ollama service.
"""

import argparse
import base64
import importlib
import json
import os
import selectors
import signal
import stat
import subprocess
import sys
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from importlib import metadata
from pathlib import Path
from typing import Any, Final, Literal, Protocol, Self
from uuid import UUID, uuid5

import httpx
from jinja2 import StrictUndefined
from jinja2.sandbox import ImmutableSandboxedEnvironment
from pydantic import Field, model_validator

from extraction_workbench.config import (
    OllamaSettings,
    ProcessingProfile,
    canonical_sha256,
    load_profile,
)
from extraction_workbench.contracts import (
    Sha256,
    StrictRecord,
    Usage,
)
from extraction_workbench.provider_contracts import (
    ROLES,
    FrozenUnit,
    PreparedRequest,
    PromptRevision,
    QuoteAnchoring,
    QuotedResponse,
    UnitContractError,
    UnitDeclaration,
    UnitKind,
    anchor_quotes,
    compact_schema,
    encoded,
    parse_response,
    prepare_request,
    prompt_template,
    provider_schema,
    sha,
)
from extraction_workbench.worker import WorkerError, WorkerReceipt, require_owned_lock

ADAPTER_VERSION: Final = "extract-local-model-v1"
COMPATIBILITY_VERSION = "extract-model-compatibility-v4"
ProbeSourceRevision = Literal["unlabelled-v1", "labelled-table-v2"]
ROOT = Path(__file__).resolve().parents[3]
MAX_ASSET_BYTES = 50_000_000
MAX_HELPER_BYTES = 2_000_000
MAX_REQUEST_BYTES = 20_000_000
NAMESPACE = UUID("42a4c9b5-a25e-4b45-b619-bc822fba0f06")
ASSET_NAMES = {"tokenizer.json", "tokenizer_config.json", "config.json", "LICENSE"}
PROBE_NAMES = (
    "calibration-ascii",
    "calibration-decimal",
    "calibration-unicode",
    "header",
    "table",
    "totals",
    "repair",
    "cancellation",
)
UNIT_KINDS: tuple[UnitKind, ...] = ("header", "table", "totals")


class ModelError(ValueError):
    def __init__(
        self,
        code: str,
        *,
        receipt: WorkerReceipt | None = None,
        events: list[dict[str, Any]] | None = None,
    ) -> None:
        super().__init__(code)
        self.code, self.receipt, self.events = code, receipt, events or []


def selected(profile: ProcessingProfile) -> OllamaSettings:
    try:
        profile = ProcessingProfile.model_validate_json(profile.model_dump_json())
        if profile.mode != "model" or not isinstance(profile.model, OllamaSettings):
            raise ValueError("mode")
        return profile.model
    except (ValueError, TypeError, AttributeError):
        raise ModelError("invalid_model_profile") from None


def regular(path: Path, maximum: int) -> bytes:
    try:
        path = path.absolute()
        if ".." in path.parts or any(p.is_symlink() for p in (path, *path.parents)):
            raise OSError("path")
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, "rb") as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_size > maximum:
                raise OSError("file")
            data = stream.read(maximum + 1)
            if len(data) != info.st_size:
                raise OSError("changed")
            return data
    except OSError:
        raise ModelError("model_asset_unavailable") from None


def strict_json(data: bytes | str) -> Any:
    def pairs(items: list[tuple[str, Any]]) -> dict[str, Any]:
        value: dict[str, Any] = {}
        for k, v in items:
            if k in value:
                raise ValueError("duplicate")
            value[k] = v
        return value

    def constant(_: str) -> Any:
        raise ValueError("nonfinite")

    return json.loads(data, object_pairs_hook=pairs, parse_constant=constant)


def verify_assets(profile: ProcessingProfile) -> dict[str, bytes]:
    settings = selected(profile)
    if {a.name for a in settings.assets} != ASSET_NAMES:
        raise ModelError("model_asset_mismatch")
    result = {}
    for asset in settings.assets:
        data = regular(Path(asset.path), MAX_ASSET_BYTES)
        if sha(data) != asset.sha256:
            raise ModelError("model_asset_mismatch")
        result[asset.name] = data
    try:
        config = strict_json(result["tokenizer_config.json"])
        if (
            not isinstance(config.get("chat_template"), str)
            or not config["chat_template"]
            or len(config["chat_template"].encode()) > 262144
        ):
            raise ValueError("template")
    except (ValueError, TypeError, AttributeError, RecursionError):
        raise ModelError("model_template_mismatch") from None
    return result


class Counter(Protocol):
    @property
    def identity_sha256(self) -> str: ...
    @property
    def template_sha256(self) -> str: ...

    def count(self, text: str) -> int: ...
    def wrap(self, text: str) -> str: ...


@dataclass(frozen=True)
class LocalTokenizer:
    backend: Any
    template: str
    identity_sha256: str
    template_sha256: str

    @classmethod
    def load(cls, profile: ProcessingProfile) -> Self:
        settings = selected(profile)
        try:
            if metadata.version("tokenizers") != settings.tokenizer_version:
                raise ModelError("tokenizer_version_mismatch")
        except metadata.PackageNotFoundError:
            raise ModelError("tokenizer_unavailable") from None
        assets = verify_assets(profile)
        try:
            module = importlib.import_module("tokenizers")
            backend = module.Tokenizer.from_str(assets["tokenizer.json"].decode("utf-8"))
            backend.no_truncation()
            backend.no_padding()
            template = strict_json(assets["tokenizer_config.json"])["chat_template"]
            identity = sha(
                encoded(
                    {
                        "version": settings.tokenizer_version,
                        "implementation": "tokenizers",
                        "assets": {k: sha(v) for k, v in assets.items()},
                        "policy": "local-raw-single-user-no-special-tokens-v1",
                    }
                )
            )
            return cls(backend, template, identity, sha(template))
        except ModelError:
            raise
        except Exception:
            raise ModelError("tokenizer_incompatible") from None

    def count(self, text: str) -> int:
        try:
            return len(self.backend.encode(text, add_special_tokens=False).ids)
        except Exception:
            raise ModelError("token_count_unavailable") from None

    def wrap(self, text: str) -> str:
        try:
            environment = ImmutableSandboxedEnvironment(
                undefined=StrictUndefined, autoescape=False, keep_trailing_newline=True
            )
            return environment.from_string(self.template).render(
                messages=[{"role": "user", "content": text}], tools=None, add_generation_prompt=True
            )
        except Exception:
            raise ModelError("model_template_mismatch") from None


class ModelIdentity(StrictRecord):
    adapter_version: Literal["extract-local-model-v1"]
    configuration_sha256: Sha256
    runtime_version: str
    model_tag: str
    model_digest: Sha256
    metadata_sha256: Sha256
    server_template_sha256: Sha256
    counting_sha256: Sha256
    wrapper_template_sha256: Sha256
    backend_extra_tokens: int = Field(ge=0, le=1)


class PreparedCall(StrictRecord):
    prompt_revision: PromptRevision = "v1"
    prepared: PreparedRequest
    identity: ModelIdentity
    body: dict[str, Any]
    request_sha256: Sha256
    sent_prompt_tokens: int = Field(ge=0)
    backend_expected_tokens: int = Field(ge=0)

    @model_validator(mode="after")
    def bound(self) -> Self:
        if (
            sha(encoded(self.body)) != self.request_sha256
            or self.prepared.counting_sha256 != self.identity.counting_sha256
            or self.prepared.unit.content.configuration_sha256 != self.identity.configuration_sha256
            or self.prepared.template_sha256
            != sha(prompt_template(self.prompt_revision, self.prepared.phase))
            or self.prepared.schema_sha256
            != sha(encoded(provider_schema(self.prepared.unit, self.prompt_revision)))
        ):
            raise ValueError("model_request_mismatch")
        return self


def request_body(
    profile: ProcessingProfile, prompt: str, unit: FrozenUnit, revision: PromptRevision = "v1"
) -> dict[str, Any]:
    return dict(
        model=selected(profile).model_tag,
        prompt=prompt,
        raw=True,
        stream=True,
        think=False,
        format=provider_schema(unit, revision),
        options=dict(
            num_ctx=profile.limits.context_tokens,
            num_predict=profile.limits.output_reserve_tokens,
            temperature=0.0,
        ),
        keep_alive="5m",
    )


def prepare_call(
    unit: FrozenUnit,
    profile: ProcessingProfile,
    tokenizer: Counter,
    identity: ModelIdentity,
    *,
    repair_output: bytes | None = None,
    repair_kind: str | None = None,
    prompt_revision: PromptRevision = "v1",
) -> PreparedCall:
    try:
        prompt_template(prompt_revision, "initial")  # Reject unrecognized revisions before work.
        identity = ModelIdentity.model_validate_json(identity.model_dump_json())
        if (
            identity.configuration_sha256 != profile.configuration_sha256
            or identity.counting_sha256 != tokenizer.identity_sha256
            or identity.wrapper_template_sha256 != tokenizer.template_sha256
        ):
            raise ModelError("model_identity_mismatch")
        bare = prepare_request(
            unit,
            profile,
            verified_overhead=identity.backend_extra_tokens,
            count_tokens=tokenizer.count,
            counting_sha256=tokenizer.identity_sha256,
            repair_output=repair_output,
            repair_kind=repair_kind,
            prompt_revision=prompt_revision,
        )
        prompt = tokenizer.wrap(bare.prompt)
        tokens = tokenizer.count(prompt)
        if type(tokens) is not int or tokens < 0:
            raise ModelError("token_count_unavailable")
        overhead = max(0, tokens - bare.rendered_prompt_tokens) + identity.backend_extra_tokens
        # Re-render the identical T025 bytes with the actual wrapper/special-token overhead.
        prepared = prepare_request(
            unit,
            profile,
            verified_overhead=overhead,
            count_tokens=tokenizer.count,
            counting_sha256=tokenizer.identity_sha256,
            repair_output=repair_output,
            repair_kind=repair_kind,
            prompt_revision=prompt_revision,
        )
        if prepared.failure is not None:
            raise ModelError("context_budget_exceeded")
        body = request_body(profile, prompt, unit, prompt_revision)
        return PreparedCall(
            prompt_revision=prompt_revision,
            prepared=prepared,
            identity=identity,
            body=body,
            request_sha256=sha(encoded(body)),
            sent_prompt_tokens=tokens,
            backend_expected_tokens=tokens + identity.backend_extra_tokens,
        )
    except ModelError:
        raise
    except UnitContractError as error:
        raise ModelError(str(error)) from None
    except (ValueError, TypeError, AttributeError):
        raise ModelError("invalid_model_request") from None


class GenerationResult(StrictRecord):
    anchoring: QuoteAnchoring | None = None
    status: Literal["passed", "failed"]
    error_code: str | None
    validation_error_kind: str | None
    response: str | None
    done_reason: str | None
    usage: Usage
    request_sha256: Sha256
    wire_sha256: Sha256
    wire_base64: str | None
    observed_wire_bytes: int = Field(ge=0)
    wire_complete: bool
    elapsed_seconds: float = Field(ge=0)

    @model_validator(mode="after")
    def bound_anchoring(self) -> Self:
        if self.anchoring is not None and (
            self.status != "passed"
            or self.response is None
            or self.anchoring.raw_response_sha256 != sha(self.response)
        ):
            raise ValueError("quote_anchor_response_mismatch")
        return self


def remaining(profile: ProcessingProfile, deadline: float) -> httpx.Timeout:
    seconds = deadline - time.monotonic()
    if seconds <= 0:
        raise ModelError("model_timeout")
    limits = profile.limits
    return httpx.Timeout(
        connect=min(limits.connect_seconds, seconds),
        write=min(limits.write_seconds, seconds),
        pool=min(limits.pool_seconds, seconds),
        read=min(limits.model_call_seconds, seconds),
    )


class ModelTransport:
    def __init__(
        self, profile: ProcessingProfile, *, transport: httpx.BaseTransport | None = None
    ) -> None:
        selected(profile)
        self.profile = ProcessingProfile.model_validate_json(profile.model_dump_json())
        self.settings = selected(self.profile)
        self.client = httpx.Client(
            base_url=self.settings.endpoint,
            transport=transport,
            trust_env=False,
            follow_redirects=False,
        )

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *args: Any) -> None:
        self.client.close()

    def _bytes(self, method: str, path: str, body: dict[str, Any] | None, deadline: float) -> bytes:
        timeout = remaining(self.profile, deadline)
        try:
            with self.client.stream(method, path, json=body, timeout=timeout) as response:
                if response.status_code != 200:
                    raise ModelError("model_http_error")
                if response.headers.get("content-encoding", "identity") != "identity":
                    raise ModelError("model_protocol_error")
                data = bytearray()
                for chunk in response.iter_bytes(chunk_size=4096):
                    remaining(self.profile, deadline)
                    if len(data) + len(chunk) > self.profile.limits.provider_response_bytes:
                        raise ModelError("response_limit_exceeded")
                    data.extend(chunk)
                return bytes(data)
        except ModelError:
            raise
        except httpx.TimeoutException:
            raise ModelError("model_timeout") from None
        except httpx.HTTPError:
            raise ModelError("model_unavailable") from None

    def metadata(
        self, method: str, path: str, *, deadline: float, body: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        if (method, path) not in {
            ("GET", "/api/version"),
            ("GET", "/api/tags"),
            ("POST", "/api/show"),
        }:
            raise ModelError("model_route_forbidden")
        if path == "/api/show" and body != {"model": self.settings.model_tag, "verbose": False}:
            raise ModelError("model_route_forbidden")
        try:
            value = strict_json(self._bytes(method, path, body, deadline))
            if not isinstance(value, dict):
                raise ValueError("object")
            return value
        except ModelError:
            raise
        except (ValueError, TypeError, RecursionError):
            raise ModelError("model_protocol_error") from None

    def identify(self, tokenizer: Counter, *, deadline: float) -> ModelIdentity:
        runtime = self.metadata("GET", "/api/version", deadline=deadline)
        tags = self.metadata("GET", "/api/tags", deadline=deadline)
        details = self.metadata(
            "POST",
            "/api/show",
            body={"model": self.settings.model_tag, "verbose": False},
            deadline=deadline,
        )
        try:
            models = [
                m
                for m in tags["models"]
                if m.get("name") == self.settings.model_tag
                or m.get("model") == self.settings.model_tag
            ]
            if (
                runtime["version"] != self.settings.expected_runtime_version
                or len(models) != 1
                or models[0]["digest"].removeprefix("sha256:") != self.settings.model_digest
            ):
                raise ValueError("identity")
            if (
                details.get("remote_host")
                or details.get("remote_model")
                or details["details"]["format"] != "gguf"
                or "cloud" in details.get("capabilities", [])
            ):
                raise ValueError("cloud")
            bos = details["model_info"]["tokenizer.ggml.add_bos_token"]
            if (
                type(bos) is not bool
                or not isinstance(details["template"], str)
                or not details["template"]
            ):
                raise ValueError("metadata")
            return ModelIdentity(
                adapter_version=ADAPTER_VERSION,
                configuration_sha256=self.profile.configuration_sha256,
                runtime_version=runtime["version"],
                model_tag=self.settings.model_tag,
                model_digest=self.settings.model_digest,
                metadata_sha256=sha(encoded(details)),
                server_template_sha256=sha(details["template"]),
                counting_sha256=tokenizer.identity_sha256,
                wrapper_template_sha256=tokenizer.template_sha256,
                backend_extra_tokens=int(bos),
            )
        except (ValueError, TypeError, KeyError, AttributeError):
            raise ModelError("model_incompatible") from None

    def generate(
        self, call: PreparedCall, *, deadline: float, on_started: Callable[[], None] | None = None
    ) -> GenerationResult:
        try:
            call = PreparedCall.model_validate_json(call.model_dump_json())
            if (
                call.body
                != request_body(
                    self.profile, call.body["prompt"], call.prepared.unit, call.prompt_revision
                )
                or call.identity.configuration_sha256 != self.profile.configuration_sha256
            ):
                raise ValueError("body")
            if (
                call.prepared.failure
                or call.backend_expected_tokens + self.profile.limits.output_reserve_tokens
                > self.profile.limits.context_tokens
            ):
                raise ValueError("budget")
        except (ValueError, TypeError, KeyError, AttributeError):
            raise ModelError("invalid_model_request") from None
        origin = time.monotonic()
        wire = bytearray()
        buffer = bytearray()
        parts: list[str] = []
        final = None
        usage = Usage(input_tokens=None, output_tokens=None)
        code = None
        kind = None
        reason = None
        private = False
        anchoring = None
        complete = False
        observed = 0
        try:
            with self.client.stream(
                "POST", "/api/generate", json=call.body, timeout=remaining(self.profile, deadline)
            ) as response:
                if response.status_code != 200:
                    raise ModelError("model_http_error")
                if response.headers.get("content-encoding", "identity") != "identity":
                    raise ModelError("model_protocol_error")
                if on_started:
                    on_started()

                def consume(line: bytes) -> None:
                    nonlocal final, private, usage, reason
                    try:
                        value = strict_json(line)
                    except (ValueError, RecursionError):
                        raise ModelError("model_protocol_error") from None
                    if not isinstance(value, dict) or final is not None:
                        raise ModelError("model_protocol_error")
                    if value.get("thinking"):
                        private = True
                        raise ModelError("unexpected_reasoning")
                    if value.get("error"):
                        raise ModelError("model_refused")
                    if value.get("model") != self.settings.model_tag:
                        raise ModelError("model_incompatible")
                    text = value.get("response", "")
                    if not isinstance(text, str) or type(value.get("done")) is not bool:
                        raise ModelError("model_protocol_error")
                    marker_text = "".join(parts)[-8:] + text
                    if "<think>" in marker_text or "</think>" in marker_text:
                        private = True
                        raise ModelError("unexpected_reasoning")
                    parts.append(text)
                    if value["done"]:
                        final = value
                        reason = value.get("done_reason")
                        counts = (value.get("prompt_eval_count"), value.get("eval_count"))
                        if any(n is not None and (type(n) is not int or n < 0) for n in counts):
                            raise ModelError("model_protocol_error")
                        usage = Usage(input_tokens=counts[0], output_tokens=counts[1])

                for chunk in response.iter_bytes(chunk_size=4096):
                    remaining(self.profile, deadline)
                    observed += len(chunk)
                    if observed > self.profile.limits.provider_response_bytes:
                        raise ModelError("response_limit_exceeded")
                    wire.extend(chunk)
                    buffer.extend(chunk)
                    while b"\n" in buffer:
                        line, _, rest = buffer.partition(b"\n")
                        buffer = bytearray(rest)
                        if line.strip():
                            consume(bytes(line))
                if buffer.strip():
                    consume(bytes(buffer))
                complete = True
            if final is None:
                raise ModelError("incomplete_response")
            if reason == "length" or (
                usage.output_tokens is not None
                and usage.output_tokens >= self.profile.limits.output_reserve_tokens
            ):
                raise ModelError("output_truncated")
            if reason != "stop":
                raise ModelError("model_incompatible")
            if (
                usage.input_tokens is None
                or usage.output_tokens is None
                or usage.input_tokens != call.backend_expected_tokens
            ):
                raise ModelError("model_incompatible")
            if call.prompt_revision == "quotes-v3":
                anchoring = anchor_quotes("".join(parts).encode(), call.prepared.unit, self.profile)
            else:
                parse_response("".join(parts).encode(), call.prepared.unit, self.profile)
        except UnitContractError as error:
            code = str(error)
            kind = error.kind
        except ModelError as error:
            code = error.code
        except httpx.TimeoutException:
            code = "model_timeout"
        except httpx.HTTPError:
            code = "model_unavailable"
        except (ValueError, TypeError, UnicodeError, RecursionError):
            code = "model_protocol_error"
        return GenerationResult(
            anchoring=anchoring,
            status="passed" if code is None else "failed",
            error_code=code,
            validation_error_kind=kind,
            response=None if private else "".join(parts),
            done_reason=reason,
            usage=usage,
            request_sha256=call.request_sha256,
            wire_sha256=sha(bytes(wire)),
            wire_base64=None if private else base64.b64encode(wire).decode(),
            observed_wire_bytes=observed,
            wire_complete=complete,
            elapsed_seconds=time.monotonic() - origin,
        )


class HelperRequest(StrictRecord):
    prompt_revision: PromptRevision = "v1"
    operation: Literal["inspect", "generate", "boundaries"]
    profile: ProcessingProfile
    unit: FrozenUnit | None
    expected_identity: ModelIdentity | None
    repair_base64: str | None
    repair_kind: Literal["syntax", "schema"] | None
    deadline: float


class ModelProbe:
    """Only owned helper processes are targeted. This never manages the model service."""

    def __init__(self, *, command: tuple[str, ...] | None = None) -> None:
        self.command = command or (
            sys.executable,
            "-m",
            "extraction_workbench.adapters.ollama",
            "_worker",
        )

    def invoke(
        self,
        request: HelperRequest,
        *,
        cancelled: threading.Event | None = None,
        cancel_on_started: bool = False,
        lock_fd: int | None = None,
    ) -> dict[str, Any]:
        if lock_fd is not None:
            try:
                require_owned_lock(lock_fd)
            except WorkerError:
                raise ModelError("model_invalid_lock") from None
        selected(request.profile)
        deadline = min(
            request.deadline, time.monotonic() + request.profile.limits.model_call_seconds
        )
        if cancelled is not None and cancelled.is_set():
            raise ModelError("model_cancelled")
        if deadline <= time.monotonic():
            raise ModelError("model_timeout")
        payload = request.model_dump_json().encode() + b"\n"
        if len(payload) > MAX_REQUEST_BYTES:
            raise ModelError("model_request_limit")
        origin = time.monotonic()
        events: list[dict[str, Any]] = []
        total = 0
        buffer = bytearray()
        sent = 0
        finished = False
        failure = None
        cancel_at = None
        reply = None
        terminated = False
        process = subprocess.Popen(
            self.command,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
            close_fds=True,
            pass_fds=() if lock_fd is None else (lock_fd,),
        )
        assert process.stdin is not None and process.stdout is not None
        try:
            with selectors.DefaultSelector() as selector:
                os.set_blocking(process.stdin.fileno(), False)
                os.set_blocking(process.stdout.fileno(), False)
                selector.register(process.stdin, selectors.EVENT_WRITE)
                selector.register(process.stdout, selectors.EVENT_READ)
                while not finished:
                    now = time.monotonic()
                    if (cancelled is not None and cancelled.is_set()) or (
                        cancel_at is not None and now >= cancel_at
                    ):
                        raise ModelError("model_cancelled")
                    if now >= deadline:
                        raise ModelError("model_timeout")
                    for key, _ in selector.select(min(0.025, deadline - now)):
                        if key.fileobj is process.stdin:
                            try:
                                sent += os.write(
                                    process.stdin.fileno(), payload[sent : sent + 16384]
                                )
                            except BrokenPipeError:
                                raise ModelError("model_worker_failed") from None
                            if sent == len(payload):
                                selector.unregister(process.stdin)
                                process.stdin.close()
                        else:
                            chunk = os.read(process.stdout.fileno(), 16384)
                            if not chunk:
                                finished = True
                                break
                            total += len(chunk)
                            if total > MAX_HELPER_BYTES:
                                raise ModelError("helper_response_limit")
                            buffer.extend(chunk)
                            while b"\n" in buffer:
                                line, _, rest = buffer.partition(b"\n")
                                buffer = bytearray(rest)
                                try:
                                    value = strict_json(bytes(line))
                                except (ValueError, RecursionError):
                                    raise ModelError("invalid_model_worker_reply") from None
                                if not isinstance(value, dict):
                                    raise ModelError("invalid_model_worker_reply")
                                if value.get("event") in {"prepared", "generation_started"}:
                                    if reply is not None or any(
                                        e.get("event") == value["event"] for e in events
                                    ):
                                        raise ModelError("invalid_model_worker_reply")
                                    events.append(value)
                                    if value["event"] == "generation_started" and cancel_on_started:
                                        cancel_at = time.monotonic() + 0.05
                                elif value.get("kind") in {"result", "error"}:
                                    if reply is not None:
                                        raise ModelError("invalid_model_worker_reply")
                                    reply = value
                                else:
                                    raise ModelError("invalid_model_worker_reply")
                if buffer.strip():
                    raise ModelError("invalid_model_worker_reply")
                if reply is None:
                    raise ModelError("model_worker_failed")
        except KeyboardInterrupt:
            failure = "model_cancelled"
        except ModelError as error:
            failure = error.code
        except (OSError, ValueError):
            failure = "model_worker_failed"
        finally:
            # This new session belongs exclusively to this invocation. Never signal Ollama.
            if process.poll() is None:
                if failure is not None:
                    terminated = True
                    try:
                        os.killpg(process.pid, signal.SIGTERM)
                    except ProcessLookupError:
                        pass
                try:
                    process.wait(timeout=min(0.2, max(0.001, deadline - time.monotonic())))
                except subprocess.TimeoutExpired:
                    terminated = True
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    process.wait()
            process.stdout.close()
            if not process.stdin.closed:
                process.stdin.close()
        receipt = WorkerReceipt(
            pid=process.pid,
            returncode=process.returncode,
            elapsed_seconds=time.monotonic() - origin,
            output_bytes=total,
            terminated=terminated,
            reaped=process.returncode is not None,
        )
        if failure is not None:
            raise ModelError(failure, receipt=receipt, events=events)
        if process.returncode != 0:
            raise ModelError("model_worker_failed", receipt=receipt, events=events)
        assert reply is not None
        if reply["kind"] == "error":
            code = reply.get("code")
            raise ModelError(
                code if isinstance(code, str) and code in SAFE_CODES else "model_worker_failed",
                receipt=receipt,
                events=events,
            )
        result = reply.get("result")
        if not isinstance(result, dict):
            raise ModelError("invalid_model_worker_reply", receipt=receipt, events=events)
        return dict(result=result, receipt=receipt.model_dump(mode="json"), events=events)

    def inspect(
        self, profile: ProcessingProfile, *, deadline: float | None = None
    ) -> dict[str, Any]:
        return self.invoke(
            HelperRequest(
                operation="inspect",
                profile=profile,
                unit=None,
                expected_identity=None,
                repair_base64=None,
                repair_kind=None,
                deadline=deadline or time.monotonic() + profile.limits.model_call_seconds,
            )
        )

    def run_unit(
        self,
        profile: ProcessingProfile,
        unit: FrozenUnit,
        *,
        expected_identity: ModelIdentity | None = None,
        repair_output: bytes | None = None,
        repair_kind: Literal["syntax", "schema"] | None = None,
        deadline: float | None = None,
        cancelled: threading.Event | None = None,
        cancel_on_started: bool = False,
        prompt_revision: PromptRevision = "v1",
        lock_fd: int | None = None,
    ) -> dict[str, Any]:
        request = HelperRequest(
            prompt_revision=prompt_revision,
            operation="generate",
            profile=profile,
            unit=unit,
            expected_identity=expected_identity,
            repair_base64=None
            if repair_output is None
            else base64.b64encode(repair_output).decode(),
            repair_kind=repair_kind,
            deadline=deadline or time.monotonic() + profile.limits.model_call_seconds,
        )
        return self.invoke(
            request,
            cancelled=cancelled,
            cancel_on_started=cancel_on_started,
            **({"lock_fd": lock_fd} if lock_fd is not None else {}),
        )


SAFE_CODES = {
    "model_invalid_lock",
    "invalid_prompt_revision",
    "invalid_model_profile",
    "model_asset_unavailable",
    "model_asset_mismatch",
    "model_template_mismatch",
    "tokenizer_unavailable",
    "tokenizer_version_mismatch",
    "tokenizer_incompatible",
    "token_count_unavailable",
    "model_incompatible",
    "model_identity_mismatch",
    "context_budget_exceeded",
    "invalid_model_request",
    "ineligible_shape_repair",
    "response_limit_exceeded",
    "invalid_frozen_unit",
    "model_timeout",
    "model_http_error",
    "model_unavailable",
    "model_protocol_error",
    "model_request_limit",
    "model_worker_failed",
    "invalid_model_worker_reply",
    "model_cancelled",
    "helper_response_limit",
    "compatibility_record_mismatch",
}


def probe_unit(
    kind: str, profile: ProcessingProfile, label: str, *, texts: tuple[str, ...] | None = None
) -> FrozenUnit:
    """Synthetic contract observations, not an ingestion/OCR/geometry quality fixture."""
    from extraction_workbench.contracts import MappingUnit
    from extraction_workbench.provider_contracts import FrozenEvidence, UnitContent

    lines = (
        texts
        or {
            "header": ("Vendor: ACME", "Invoice: INV-26", "Date: 2026-10-21", "Currency: USD"),
            "table": ("Bolt 2 3.00 6.00", "Bolt 2 3.00 6.00"),
            "totals": ("Subtotal: 6.00", "Tax: 0.00", "Total: 6.00"),
        }[kind]
    )
    namespace = uuid5(NAMESPACE, label + "/" + sha(encoded(lines)))
    attempt = uuid5(namespace, "attempt")
    document = uuid5(namespace, "document")
    observation = uuid5(namespace, "observation")
    regions = tuple(uuid5(namespace, f"region/{n}") for n in range(len(lines)))
    tokens = tuple(uuid5(namespace, f"token/{n}") for n in range(len(lines)))
    declaration = UnitDeclaration.model_validate_json(
        encoded(
            dict(
                primary_page=1,
                kind=kind,
                groups=[[str(r)] for r in regions],
                expected_roles=ROLES[kind],
                context_token_ids=[],
            )
        )
    )
    evidence = tuple(
        FrozenEvidence(
            handle=f"e{n}",
            primary=True,
            observation_id=observation,
            page_number=1,
            region_id=regions[n],
            token_ids=(tokens[n],),
            start=0,
            end=len(text),
            text=text,
        )
        for n, text in enumerate(lines)
    )
    content = UnitContent(
        policy="extract-mapping-units-v1",
        source_sha256=sha(encoded(lines)),
        document_id=document,
        attempt_id=attempt,
        configuration_sha256=profile.configuration_sha256,
        conventions=profile.conventions,
        observation_sha256=(
            sha(encoded({"fixture": "synthetic-contract-observation", "lines": lines})),
        ),
        ordinal=0,
        declaration=declaration,
        evidence=evidence,
    )
    h = canonical_sha256(content)
    unit = MappingUnit(
        unit_id=uuid5(attempt, f"extract-mapping-units-v1/0/{h}"),
        attempt_id=attempt,
        primary_page=1,
        page_numbers=(1,),
        kind=declaration.kind,
        expected_roles=declaration.expected_roles,
        primary_region_ids=regions,
        primary_token_ids=tokens,
        context_token_ids=(),
        input_sha256=h,
        state="pending",
        error=None,
    )
    return FrozenUnit(unit=unit, content=content)


def probe_units(
    profile: ProcessingProfile, *, source_revision: ProbeSourceRevision = "unlabelled-v1"
) -> dict[str, FrozenUnit]:
    if not isinstance(source_revision, str) or source_revision not in {
        "unlabelled-v1",
        "labelled-table-v2",
    }:
        raise ModelError("invalid_probe_source_revision")
    units = {
        name: probe_unit(
            "table" if name == "table" else "totals" if name == "totals" else "header",
            profile,
            name,
        )
        for name in PROBE_NAMES
    }
    # Calibration variants are fixed before any model output, not selected to force agreement.
    units["calibration-decimal"] = probe_unit(
        "header",
        profile,
        "calibration-decimal",
        texts=("Vendor: ACME 12.00", "Invoice: INV-26", "Date: 2026-10-21", "Currency: USD"),
    )
    units["calibration-unicode"] = probe_unit(
        "header",
        profile,
        "calibration-unicode",
        texts=("Vendor: Ångström", "Invoice: INV-26", "Date: 2026-10-21", "Currency: EUR"),
    )
    if source_revision == "labelled-table-v2":
        line = "Description: Bolt | Quantity: 2 | Unit price: 3.00 | Line total: 6.00"
        units["table"] = probe_unit("table", profile, "table-labelled-v2", texts=(line, line))
    return units


def source_manifest(units: dict[str, FrozenUnit], revision: ProbeSourceRevision) -> dict[str, Any]:
    return dict(
        version="extract-model-probe-sources-v1",
        source_revision=revision,
        units_sha256=sha(
            encoded({name: unit.model_dump(mode="json") for name, unit in units.items()})
        ),
        unit_input_sha256={name: unit.unit.input_sha256 for name, unit in units.items()},
        unit_source_sha256={name: unit.content.source_sha256 for name, unit in units.items()},
    )


def boundary_checks(
    profile: ProcessingProfile,
    tokenizer: Counter,
    identity: ModelIdentity,
    *,
    prompt_revision: PromptRevision = "v1",
) -> dict[str, Any]:
    prompt_template(prompt_revision, "initial")

    def find(target: int, measure: Callable[[int], int]) -> int:
        lo, hi = 0, 6000
        for _ in range(14):
            if lo >= hi:
                break
            mid = (lo + hi) // 2
            if measure(mid) < target:
                lo = mid + 1
            else:
                hi = mid
        for n in range(max(0, lo - 3), min(6000, lo + 3) + 1):
            if measure(n) == target:
                return n
        raise ModelError("model_incompatible")

    def dense(n: int) -> FrozenUnit:
        return probe_unit("header", profile, "evidence-boundary", texts=("Vendor:" + (" x" * n),))

    def evidence_count(n: int) -> int:
        return tokenizer.count(encoded(dense(n).content.provider_data()))

    unit = probe_unit("header", profile, "repair-boundary")

    def full_count(n: int) -> int:
        p = prepare_request(
            unit,
            profile,
            count_tokens=tokenizer.count,
            counting_sha256=tokenizer.identity_sha256,
            verified_overhead=0,
            repair_output=b"{" + b" x" * n,
            repair_kind="syntax",
            prompt_revision=prompt_revision,
        )
        return (
            tokenizer.count(tokenizer.wrap(p.prompt))
            + identity.backend_extra_tokens
            + profile.limits.output_reserve_tokens
        )

    values = []
    for name, target, measure in (
        ("evidence", profile.limits.evidence_tokens_per_unit, evidence_count),
        ("context", profile.limits.context_tokens, full_count),
    ):
        low = find(target, measure)
        high = find(target + 1, measure)
        if name == "evidence":
            if tokenizer.count(encoded(dense(low).content.provider_data())) != target:
                raise ModelError("model_incompatible")
            prepare_call(dense(low), profile, tokenizer, identity, prompt_revision=prompt_revision)
            try:
                prepare_call(
                    dense(high), profile, tokenizer, identity, prompt_revision=prompt_revision
                )
            except ModelError as error:
                if error.code != "context_budget_exceeded":
                    raise
            else:
                raise ModelError("model_incompatible")
        else:
            prepare_call(
                unit,
                profile,
                tokenizer,
                identity,
                repair_output=b"{" + b" x" * low,
                repair_kind="syntax",
                prompt_revision=prompt_revision,
            )
            try:
                prepare_call(
                    unit,
                    profile,
                    tokenizer,
                    identity,
                    repair_output=b"{" + b" x" * high,
                    repair_kind="syntax",
                    prompt_revision=prompt_revision,
                )
            except ModelError as error:
                if error.code != "context_budget_exceeded":
                    raise
            else:
                raise ModelError("model_incompatible")
        values.append(
            dict(
                name=name,
                limit=target,
                safe_count=measure(low),
                rejected_count=measure(high),
                safe_filler=low,
                rejected_filler=high,
            )
        )
    return {
        "status": "passed",
        "prompt_revision": prompt_revision,
        "checks": values,
        "counting_sha256": tokenizer.identity_sha256,
        "generation_requests": 0,
    }


def _perform(request: HelperRequest, emit: Callable[[dict[str, Any]], None]) -> dict[str, Any]:
    tokenizer = LocalTokenizer.load(request.profile)
    if request.operation == "boundaries":
        if request.expected_identity is None:
            raise ModelError("model_identity_mismatch")
        return boundary_checks(
            request.profile,
            tokenizer,
            request.expected_identity,
            prompt_revision=request.prompt_revision,
        )
    with ModelTransport(request.profile) as transport:
        identity = transport.identify(tokenizer, deadline=request.deadline)
        if request.expected_identity is not None and identity != request.expected_identity:
            raise ModelError("model_identity_mismatch")
        if request.operation == "inspect":
            return identity.model_dump(mode="json")
        if request.unit is None:
            raise ModelError("invalid_model_request")
        try:
            prior = (
                None
                if request.repair_base64 is None
                else base64.b64decode(request.repair_base64, validate=True)
            )
        except ValueError:
            raise ModelError("invalid_model_request") from None
        call = prepare_call(
            request.unit,
            request.profile,
            tokenizer,
            identity,
            repair_output=prior,
            repair_kind=request.repair_kind,
            prompt_revision=request.prompt_revision,
        )
        emit({"event": "prepared", "call": call.model_dump(mode="json")})
        result = transport.generate(
            call,
            deadline=request.deadline,
            on_started=lambda: emit({"event": "generation_started"}),
        )
        return {"call": call.model_dump(mode="json"), "generation": result.model_dump(mode="json")}


def _worker() -> int:
    def emit(value: dict[str, Any]) -> None:
        print(encoded(value), flush=True)

    try:
        raw = sys.stdin.buffer.read(MAX_REQUEST_BYTES + 1)
        if len(raw) > MAX_REQUEST_BYTES:
            raise ModelError("model_request_limit")
        request = HelperRequest.model_validate_json(raw)
        if request.deadline <= time.monotonic():
            raise ModelError("model_timeout")
        result = _perform(request, emit)
        emit({"kind": "result", "result": result})
    except ModelError as error:
        emit(
            {
                "kind": "error",
                "code": error.code if error.code in SAFE_CODES else "model_worker_failed",
            }
        )
    except Exception:
        emit({"kind": "error", "code": "model_worker_failed"})
    return 0


def implementation_identity() -> dict[str, Any]:
    from importlib.resources import files

    return dict(
        adapter_sha256=sha(regular(Path(__file__), MAX_ASSET_BYTES)),
        lock_sha256=sha(regular(ROOT / "uv.lock", MAX_ASSET_BYTES)),
        provider_contracts_sha256=sha(
            regular(ROOT / "src/extraction_workbench/provider_contracts.py", MAX_ASSET_BYTES)
        ),
        templates={
            name: sha(files("extraction_workbench").joinpath("prompts", name).read_bytes())
            for name in (
                "extract-v1.jinja",
                "repair-v1.jinja",
                "extract-offsets-v2.jinja",
                "repair-offsets-v2.jinja",
                "extract-quotes-v3.jinja",
                "repair-quotes-v3.jinja",
            )
        },
        schemas={kind: sha(encoded(compact_schema(kind))) for kind in UNIT_KINDS},
        quote_contract=dict(
            policy="extract-quote-anchors-v1",
            base_schema_sha256=sha(encoded(QuotedResponse.model_json_schema())),
            handle_enum="complete-supplied-unit-universe",
            matching="exact-unique-overlapping-codepoints",
        ),
    )


def verify_compatibility(
    root: Path,
    profile: ProcessingProfile,
    identity: ModelIdentity,
    *,
    prompt_revision: PromptRevision = "v1",
    source_revision: ProbeSourceRevision = "unlabelled-v1",
) -> dict[str, Any]:
    try:
        prompt_template(prompt_revision, "initial")
        expected_units = probe_units(profile, source_revision=source_revision)
        receipt = strict_json(regular(root / "READY.json", MAX_HELPER_BYTES))
        if (
            receipt["version"] != COMPATIBILITY_VERSION
            or receipt["prompt_revision"] != prompt_revision
            or receipt["source_revision"] != source_revision
            or receipt["status"] != "passed"
            or receipt["identity"] != identity.model_dump(mode="json")
            or receipt["implementation"] != implementation_identity()
            or receipt["configuration_sha256"] != profile.configuration_sha256
            or receipt["probe_names"] != list(PROBE_NAMES)
            or receipt["generation_requests"] != 8
            or receipt["backend_compute_stop_confirmed"] is not None
            or receipt["maximum_generation_requests"] != 8
            or receipt["outcome_count"] != 8
            or receipt["error_code"] is not None
            or receipt["proposal_only"] is not True
            or receipt["approval_available"] is not False
            or receipt["quality_gate"] != "not_assessed"
        ):
            raise ValueError("identity")
        required = {
            "configuration.json",
            "units.json",
            "sources.json",
            "inventory.json",
            "boundaries.json",
            "repair-origin.json",
            "outcomes.json",
            "cancellation-failure.json",
            *(name + ".json" for name in PROBE_NAMES[:-1]),
        }
        if set(receipt["files"]) != required:
            raise ValueError("members")
        for name, h in receipt["files"].items():
            if (
                not isinstance(name, str)
                or "/" in name
                or ".." in name
                or sha(regular(root / name, MAX_REQUEST_BYTES)) != h
            ):
                raise ValueError("member")
        records = strict_json(regular(root / "outcomes.json", MAX_REQUEST_BYTES))
        if (
            len(records) != 8
            or [r["name"] for r in records] != list(PROBE_NAMES)
            or any(r["status"] != "passed" for r in records)
        ):
            raise ValueError("outcomes")

        def read(name: str) -> Any:
            return strict_json(regular(root / name, MAX_REQUEST_BYTES))

        def reaped(value: dict[str, Any], *, success: bool = True) -> None:
            worker = WorkerReceipt.model_validate(value["receipt"])
            if not worker.reaped or (success and worker.returncode != 0):
                raise ValueError("worker")

        if ProcessingProfile.model_validate_json(encoded(read("configuration.json"))) != profile:
            raise ValueError("configuration")
        inventory = read("inventory.json")
        reaped(inventory)
        if ModelIdentity.model_validate(inventory["result"]) != identity:
            raise ValueError("inventory")
        boundaries = read("boundaries.json")
        reaped(boundaries)
        checks = boundaries["result"]
        expected_limits = (profile.limits.evidence_tokens_per_unit, profile.limits.context_tokens)
        if (
            checks["status"] != "passed"
            or checks["prompt_revision"] != prompt_revision
            or checks["generation_requests"] != 0
            or checks["counting_sha256"] != identity.counting_sha256
            or [
                (c["name"], c["limit"], c["safe_count"], c["rejected_count"])
                for c in checks["checks"]
            ]
            != [
                (name, limit, limit, limit + 1)
                for name, limit in zip(("evidence", "context"), expected_limits, strict=True)
            ]
        ):
            raise ValueError("boundaries")
        units = read("units.json")
        if units != {name: unit.model_dump(mode="json") for name, unit in expected_units.items()}:
            raise ValueError("units")
        if read("sources.json") != source_manifest(expected_units, source_revision):
            raise ValueError("sources")
        for name, outcome in zip(PROBE_NAMES, records, strict=True):
            unit = FrozenUnit.model_validate_json(encoded(units[name]))
            if outcome["unit_input_sha256"] != unit.unit.input_sha256:
                raise ValueError("unit")
            if name == "cancellation":
                cancelled = read("cancellation-failure.json")
                reaped(cancelled, success=False)
                if (
                    cancelled["error_code"] != "model_cancelled"
                    or cancelled["backend_compute_stop_confirmed"] is not None
                ):
                    raise ValueError("cancellation")
                events = cancelled["events"]
            else:
                result = read(name + ".json")
                reaped(result)
                events = result["events"]
                call = PreparedCall.model_validate_json(encoded(result["result"]["call"]))
                generation = GenerationResult.model_validate_json(
                    encoded(result["result"]["generation"])
                )
                if (
                    call.identity != identity
                    or call.prompt_revision != prompt_revision
                    or call.prepared.unit != unit
                    or generation.status != "passed"
                    or generation.request_sha256 != call.request_sha256
                    or generation.usage.input_tokens != call.backend_expected_tokens
                    or generation.done_reason != "stop"
                    or not generation.wire_complete
                    or generation.wire_base64 is None
                    or sha(base64.b64decode(generation.wire_base64, validate=True))
                    != generation.wire_sha256
                ):
                    raise ValueError("generation")
                checked_response(call, generation, profile)
                if name in {"header", "table", "totals", "repair"}:
                    check_literals(unit, generation)
                if call.prepared.phase != ("repair" if name == "repair" else "initial"):
                    raise ValueError("phase")
            if [e.get("event") for e in events] != ["prepared", "generation_started"]:
                raise ValueError("events")
            event_call = PreparedCall.model_validate_json(encoded(events[0]["call"]))
            if (
                event_call.identity != identity
                or event_call.prepared.unit != unit
                or event_call.prompt_revision != prompt_revision
            ):
                raise ValueError("event_call")
        origin = read("repair-origin.json")
        if (
            origin["call_number"] != 1
            or origin["prompt_revision"] != prompt_revision
            or origin["source_revision"] != source_revision
            or origin["prior_base64"] != "ew=="
            or origin["unit_input_sha256"] != records[6]["unit_input_sha256"]
        ):
            raise ValueError("repair")
        if not isinstance(receipt, dict):
            raise ValueError("receipt")
        return receipt
    except (ModelError, ValueError, TypeError, KeyError, AttributeError, RecursionError):
        raise ModelError("compatibility_record_mismatch") from None


def checked_response(
    call: PreparedCall, result: GenerationResult, profile: ProcessingProfile
) -> None:
    if result.status != "passed" or result.response is None:
        raise ModelError(result.error_code or "model_incompatible")
    if call.prompt_revision == "quotes-v3":
        expected = anchor_quotes(result.response.encode(), call.prepared.unit, profile)
        if result.anchoring != expected:
            raise ModelError("invalid_evidence")
    else:
        if result.anchoring is not None:
            raise ModelError("invalid_evidence")
        parse_response(result.response.encode(), call.prepared.unit, profile)


def check_literals(unit: FrozenUnit, result: GenerationResult) -> None:
    if result.status != "passed" or result.response is None:
        raise ModelError(result.error_code or "model_incompatible")
    # Independently declared printed strings for these synthetic compatibility units only.
    expected = {
        "header": (("ACME", "INV-26", "2026-10-21", "USD"),),
        "table": (("Bolt", "2", "3.00", "6.00"), ("Bolt", "2", "3.00", "6.00")),
        "totals": (("6.00", "0.00", "6.00"),),
    }[unit.unit.kind]
    if result.anchoring is not None:
        if result.anchoring.unit_input_sha256 != unit.unit.input_sha256:
            raise ModelError("invalid_evidence")
        response = result.anchoring.proposal.model_dump(mode="json")
    else:
        response = strict_json(result.response)
    rows = (
        [r["fields"] for r in response["rows"]]
        if unit.unit.kind == "table"
        else [response["fields"]]
    )
    source = {e.handle: e.text or "" for e in unit.content.evidence}
    values = tuple(
        tuple(
            " ".join(source[s["id"]][s["start"] : s["end"]] for s in f["spans"])
            if f["status"] == "extracted"
            and all(s["start"] is not None and s["end"] is not None for s in f["spans"])
            else None
            for f in row
        )
        for row in rows
    )
    if values != expected:
        raise ModelError("model_incompatible")
    # Equal amounts on different printed lines are not interchangeable evidence.
    if unit.unit.kind != "table":
        for index, field in enumerate(rows[0]):
            if any(span["id"] != unit.content.evidence[index].handle for span in field["spans"]):
                raise ModelError("model_incompatible")


def compatibility_probe(
    profile: ProcessingProfile,
    output: Path,
    *,
    probe: ModelProbe | None = None,
    prompt_revision: PromptRevision = "v1",
    source_revision: ProbeSourceRevision = "unlabelled-v1",
) -> dict[str, Any]:
    selected(profile)
    try:
        prompt_template(prompt_revision, "initial")
    except UnitContractError as error:
        raise ModelError(str(error)) from None
    units = probe_units(profile, source_revision=source_revision)
    output = output.absolute()
    if ".." in output.parts or any(p.is_symlink() for p in (output, *output.parents)):
        raise ModelError("invalid_model_request")
    output.mkdir(mode=0o700)
    hashes: dict[str, str] = {}

    def save(name: str, value: Any) -> None:
        data = encoded(value).encode()
        with (output / name).open("xb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        (output / name).chmod(0o400)
        hashes[name] = sha(data)

    implementation = implementation_identity()
    save("configuration.json", profile.model_dump(mode="json"))
    save("units.json", {name: u.model_dump(mode="json") for name, u in units.items()})
    save("sources.json", source_manifest(units, source_revision))
    outcomes = []
    identity = None
    requests = 0
    overall = "failed"
    error_code = None
    engine = probe or ModelProbe()
    deadline = time.monotonic() + profile.limits.attempt_deadline_seconds
    try:
        inventory = engine.inspect(profile, deadline=deadline)
        save("inventory.json", inventory)
        identity = ModelIdentity.model_validate_json(encoded(inventory["result"]))
        boundaries = engine.invoke(
            HelperRequest(
                operation="boundaries",
                prompt_revision=prompt_revision,
                profile=profile,
                unit=None,
                expected_identity=identity,
                repair_base64=None,
                repair_kind=None,
                deadline=deadline,
            )
        )
        save("boundaries.json", boundaries)
        if boundaries["result"]["status"] != "passed":
            raise ModelError("model_incompatible")
        if boundaries["result"]["prompt_revision"] != prompt_revision:
            raise ModelError("model_identity_mismatch")
        for name in PROBE_NAMES:
            unit = units[name]
            if name == "repair":
                save(
                    "repair-origin.json",
                    {
                        "origin": "explicit synthetic malformed prior; "
                        "not an actual failed model response",
                        "call_number": 1,
                        "prompt_revision": prompt_revision,
                        "source_revision": source_revision,
                        "unit_input_sha256": unit.unit.input_sha256,
                        "prior_base64": base64.b64encode(b"{").decode(),
                    },
                )
            try:
                result = engine.run_unit(
                    profile,
                    unit,
                    expected_identity=identity,
                    repair_output=b"{" if name == "repair" else None,
                    repair_kind="syntax" if name == "repair" else None,
                    deadline=deadline,
                    cancel_on_started=name == "cancellation",
                    prompt_revision=prompt_revision,
                )
                requests += int(
                    any(e.get("event") == "generation_started" for e in result["events"])
                )
                save(name + ".json", result)
                if name == "cancellation":
                    raise ModelError("cancellation_inconclusive")
                call = PreparedCall.model_validate_json(encoded(result["result"]["call"]))
                generation = GenerationResult.model_validate_json(
                    encoded(result["result"]["generation"])
                )
                if (
                    call.identity != identity
                    or call.prompt_revision != prompt_revision
                    or call.prepared.unit != unit
                    or generation.status != "passed"
                ):
                    raise ModelError(generation.error_code or "model_incompatible")
                checked_response(call, generation, profile)
                if name in {"header", "table", "totals", "repair"}:
                    check_literals(unit, generation)
                outcomes.append(
                    {
                        "name": name,
                        "status": "passed",
                        "unit_input_sha256": unit.unit.input_sha256,
                        "generation_request": True,
                    }
                )
            except ModelError as error:
                started = any(e.get("event") == "generation_started" for e in error.events)
                if error.receipt is not None:
                    requests += int(started)
                    save(
                        name + "-failure.json",
                        {
                            "error_code": error.code,
                            "receipt": error.receipt.model_dump(mode="json"),
                            "events": error.events,
                            "backend_compute_stop_confirmed": None,
                        },
                    )
                if (
                    name == "cancellation"
                    and error.code == "model_cancelled"
                    and started
                    and error.receipt is not None
                    and error.receipt.reaped
                ):
                    outcomes.append(
                        {
                            "name": name,
                            "status": "passed",
                            "unit_input_sha256": unit.unit.input_sha256,
                            "generation_request": True,
                            "backend_compute_stop_confirmed": None,
                        }
                    )
                else:
                    outcomes.append(
                        {
                            "name": name,
                            "status": "failed",
                            "error_code": error.code,
                            "unit_input_sha256": unit.unit.input_sha256,
                        }
                    )
                    raise
        if requests != 8:
            raise ModelError("model_probe_failed")
        overall = "passed"
    except KeyboardInterrupt:
        error_code = "model_cancelled"
    except ModelError as error:
        error_code = error.code
        if error.receipt is not None:
            save(
                "probe-failure.json",
                {
                    "error_code": error.code,
                    "receipt": error.receipt.model_dump(mode="json"),
                    "events": error.events,
                },
            )
    except Exception:
        error_code = "model_probe_failed"
    save("outcomes.json", outcomes)
    receipt = dict(
        version=COMPATIBILITY_VERSION,
        prompt_revision=prompt_revision,
        source_revision=source_revision,
        status=overall,
        error_code=error_code,
        configuration_sha256=profile.configuration_sha256,
        identity=None if identity is None else identity.model_dump(mode="json"),
        implementation=implementation,
        probe_names=list(PROBE_NAMES),
        outcome_count=len(outcomes),
        generation_requests=requests,
        maximum_generation_requests=8,
        backend_compute_stop_confirmed=None,
        proposal_only=True,
        approval_available=False,
        quality_gate="not_assessed",
        files=hashes,
    )
    with (output / "READY.json").open("xb") as stream:
        stream.write(encoded(receipt).encode())
    (output / "READY.json").chmod(0o400)
    return receipt


def main(argv: list[str] | None = None) -> int:
    args_list = sys.argv[1:] if argv is None else argv
    if args_list == ["_worker"]:
        return _worker()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("inspect", "probe"))
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    parser.add_argument(
        "--prompt-revision", choices=("v1", "offsets-v2", "quotes-v3"), default="v1"
    )
    parser.add_argument(
        "--source-revision", choices=("unlabelled-v1", "labelled-table-v2"), default="unlabelled-v1"
    )
    args = parser.parse_args(args_list)
    try:
        profile = load_profile(args.config)
        if args.command == "inspect":
            result = ModelProbe().inspect(profile)
            result["readiness"] = "unverified"
            code = 0
        else:
            if args.output is None:
                raise ModelError("invalid_model_request")
            result = compatibility_probe(
                profile,
                args.output,
                prompt_revision=args.prompt_revision,
                source_revision=args.source_revision,
            )
            code = 0 if result["status"] == "passed" else 1
        print(encoded(result))
        return code
    except ModelError as error:
        print(encoded({"error_code": error.code, "readiness": "unverified"}), file=sys.stderr)
        return 2
    except Exception:
        print(
            encoded({"error_code": "model_operation_failed", "readiness": "unverified"}),
            file=sys.stderr,
        )
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
