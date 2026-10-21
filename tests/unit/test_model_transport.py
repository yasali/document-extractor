"""Independent transport/counter fixtures; no real tokenizer, model or service."""

import json
import time
from pathlib import Path

import httpx
import pytest
from test_mapping_units import example, freeze

from extraction_workbench.adapters.ollama import (
    LocalTokenizer,
    ModelError,
    ModelIdentity,
    ModelProbe,
    ModelTransport,
    boundary_checks,
    check_literals,
    compatibility_probe,
    prepare_call,
    probe_unit,
    verify_assets,
    verify_compatibility,
)
from extraction_workbench.config import load_profile
from extraction_workbench.provider_contracts import ROLES, encoded, sha
from extraction_workbench.worker import WorkerReceipt

ROOT = Path(__file__).resolve().parents[2]


class FakeTokenizer:
    identity_sha256 = "a" * 64
    template_sha256 = "b" * 64

    def count(self, text):
        return len(text.split())

    def wrap(self, text):
        return "<user> " + text + " </user> <assistant>"


def profile(**limits):
    p = load_profile(ROOT / "configs/extract-model.toml")
    return p.model_copy(update={"limits": p.limits.model_copy(update=limits)})


def service(p, *, fault=None, generation=None):
    seen = []

    def handler(request):
        seen.append(request)
        path = request.url.path
        if path == "/api/version":
            value = {"version": p.model.expected_runtime_version if fault != "runtime" else "wrong"}
        elif path == "/api/tags":
            value = {
                "models": [
                    {
                        "name": p.model.model_tag,
                        "digest": p.model.model_digest if fault != "digest" else "f" * 64,
                    }
                ]
                if fault != "tag"
                else []
            }
        elif path == "/api/show":
            value = {
                "template": "fixed template",
                "parameters": "fixed settings",
                "details": {"format": "gguf"},
                "model_info": {"tokenizer.ggml.add_bos_token": False},
            }
            if fault == "cloud":
                value["remote_host"] = "remote"
            if fault == "bos":
                value["model_info"]["tokenizer.ggml.add_bos_token"] = "unknown"
        elif path == "/api/generate":
            return (
                generation(request)
                if generation
                else httpx.Response(500, json={"error": "fixture"})
            )
        else:
            raise AssertionError(path)
        if fault == "redirect":
            return httpx.Response(302, headers={"location": "https://example.invalid"})
        return httpx.Response(200, json=value)

    return httpx.MockTransport(handler), seen


def test_identity_checks_are_explicit_local_and_no_inference():
    p = profile()
    transport, seen = service(p)
    with ModelTransport(p, transport=transport) as client:
        identity = client.identify(FakeTokenizer(), deadline=time.monotonic() + 5)
    assert isinstance(identity, ModelIdentity) and identity.model_digest == p.model.model_digest
    assert [r.url.path for r in seen] == ["/api/version", "/api/tags", "/api/show"]
    assert identity.backend_extra_tokens == 0


@pytest.mark.parametrize("fault", ["runtime", "digest", "tag", "cloud", "bos", "redirect"])
def test_wrong_provider_identity_or_redirect_fails_closed(fault):
    p = profile()
    transport, seen = service(p, fault=fault)
    with ModelTransport(p, transport=transport) as client:
        with pytest.raises(ModelError):
            client.identify(FakeTokenizer(), deadline=time.monotonic() + 5)
    assert all(r.url.path != "/api/generate" for r in seen)


def call_fixture(**limits):
    p, records, declarations = example(**limits)
    unit = freeze(p, records, declarations).units[0]
    transport, _ = service(p)
    with ModelTransport(p, transport=transport) as client:
        identity = client.identify(FakeTokenizer(), deadline=time.monotonic() + 5)
    return p, unit, identity


def valid_response(call):
    unit = call.prepared.unit
    response = {
        "fields": [{"role": r, "status": "missing", "spans": []} for r in unit.unit.expected_roles],
        "rows": [],
    }
    if unit.unit.kind == "table":
        response = dict(
            fields=[],
            rows=[
                dict(group=n, fields=response["fields"]) for n in range(len(unit.content.groups))
            ],
        )
    return {
        "model": call.identity.model_tag,
        "response": json.dumps(response),
        "done": True,
        "done_reason": "stop",
        "prompt_eval_count": call.sent_prompt_tokens,
        "eval_count": 10,
    }


def test_full_wrapper_count_schema_reserve_and_repair_universe():
    p, unit, identity = call_fixture()
    initial = prepare_call(unit, p, FakeTokenizer(), identity)
    repaired = prepare_call(
        unit, p, FakeTokenizer(), identity, repair_output=b"{", repair_kind="syntax"
    )
    assert initial.body["raw"] is True and initial.body["stream"] is True
    assert initial.body["options"] == {"num_ctx": 4096, "num_predict": 1024, "temperature": 0.0}
    assert initial.sent_prompt_tokens == FakeTokenizer().count(initial.body["prompt"])
    assert initial.sent_prompt_tokens > initial.prepared.rendered_prompt_tokens
    assert (
        initial.prepared.unit == repaired.prepared.unit
        and initial.prepared.evidence_sha256 == repaired.prepared.evidence_sha256
    )
    assert initial.prepared.output_reserve_tokens == 1024


@pytest.mark.parametrize(
    "fault,code",
    [
        ("length", "output_truncated"),
        ("unfinished", "incomplete_response"),
        ("count", "model_incompatible"),
        ("reason", "model_incompatible"),
        ("refusal", "model_refused"),
        ("thinking", "unexpected_reasoning"),
        ("schema", "invalid_model_output"),
        ("foreign", "invalid_evidence"),
        ("model", "model_incompatible"),
    ],
)
def test_generation_failure_is_retained_and_not_repaired(fault, code):
    p, unit, identity = call_fixture()
    call = prepare_call(unit, p, FakeTokenizer(), identity)
    value = valid_response(call)
    if fault == "length":
        value["done_reason"] = "length"
    elif fault == "unfinished":
        value["done"] = False
    elif fault == "count":
        value["prompt_eval_count"] += 1
    elif fault == "reason":
        value["done_reason"] = "unknown"
    elif fault == "refusal":
        value["error"] = "refused"
    elif fault == "thinking":
        value["thinking"] = "PRIVATE SENTINEL"
    elif fault == "schema":
        value["response"] = "{}"
    elif fault == "foreign":
        r = json.loads(value["response"])
        r["fields"][0].update(status="extracted", spans=[{"id": "foreign", "start": 0, "end": 1}])
        value["response"] = json.dumps(r)
    elif fault == "model":
        value["model"] = "other"
    transport, _ = service(
        p, generation=lambda _: httpx.Response(200, content=json.dumps(value).encode() + b"\n")
    )
    with ModelTransport(p, transport=transport) as client:
        result = client.generate(call, deadline=time.monotonic() + 5)
    assert result.error_code == code and result.status == "failed"
    if fault == "thinking":
        assert (
            result.wire_base64 is None
            and result.response is None
            and "PRIVATE" not in result.model_dump_json()
        )


def test_successful_stream_keeps_exact_response_and_known_counts():
    p, unit, identity = call_fixture()
    call = prepare_call(unit, p, FakeTokenizer(), identity)
    value = valid_response(call)
    text = value.pop("response")
    value["response"] = ""
    body = (
        json.dumps({"model": identity.model_tag, "response": text, "done": False})
        + "\n"
        + json.dumps(value)
        + "\n"
    )
    transport, _ = service(p, generation=lambda _: httpx.Response(200, content=body.encode()))
    with ModelTransport(p, transport=transport) as client:
        result = client.generate(call, deadline=time.monotonic() + 5)
    assert (
        result.status == "passed"
        and result.response == text
        and result.usage.input_tokens == call.sent_prompt_tokens
    )
    assert result.usage.output_tokens == 10 and result.wire_base64


@pytest.mark.parametrize(
    "fault",
    [
        "missing_count",
        "bool_count",
        "negative_count",
        "malformed",
        "http",
        "duplicate",
        "oversized",
        "after_done",
    ],
)
def test_bounded_protocol_and_unknown_usage(fault):
    p, unit, identity = call_fixture()
    call = prepare_call(unit, p, FakeTokenizer(), identity)
    value = valid_response(call)
    if fault == "missing_count":
        value.pop("prompt_eval_count")
        value.pop("eval_count")
    elif fault == "bool_count":
        value["eval_count"] = True
    elif fault == "negative_count":
        value["eval_count"] = -1
    data = json.dumps(value).encode() + b"\n"
    if fault == "malformed":
        data = b"{\n"
    elif fault == "duplicate":
        data = b'{"done":true,"done":true}\n'
    elif fault == "oversized":
        data = b" " * (p.limits.provider_response_bytes + 1)
    elif fault == "after_done":
        data += b"{}\n"
    transport, _ = service(
        p, generation=lambda _: httpx.Response(503 if fault == "http" else 200, content=data)
    )
    with ModelTransport(p, transport=transport) as client:
        result = client.generate(call, deadline=time.monotonic() + 5)
    assert result.status == "failed"
    if fault == "missing_count":
        assert result.usage.input_tokens is None and result.usage.output_tokens is None


def test_expired_deadline_does_not_open_a_request():
    p = profile()
    transport, seen = service(p)
    with ModelTransport(p, transport=transport) as client:
        with pytest.raises(ModelError, match="model_timeout"):
            client.identify(FakeTokenizer(), deadline=time.monotonic() - 1)
    assert not seen


def test_unapproved_routes_and_modified_body_rejected():
    p, unit, identity = call_fixture()
    call = prepare_call(unit, p, FakeTokenizer(), identity)
    transport, seen = service(p)
    with ModelTransport(p, transport=transport) as client:
        with pytest.raises(ModelError):
            client.metadata("GET", "/api/pull", deadline=time.monotonic() + 1)
        bad = call.model_copy(update={"body": {**call.body, "model": "other"}})
        with pytest.raises(ModelError):
            client.generate(bad, deadline=time.monotonic() + 1)
    assert not seen


def test_optional_tokenizer_is_not_imported_by_module_and_missing_is_safe(monkeypatch):
    import extraction_workbench.adapters.ollama as mod

    monkeypatch.setattr(
        mod.metadata,
        "version",
        lambda _: (_ for _ in ()).throw(mod.metadata.PackageNotFoundError()),
    )
    with pytest.raises(ModelError, match="tokenizer_unavailable"):
        LocalTokenizer.load(profile())


def fake_assets(tmp_path, p):
    import hashlib

    from extraction_workbench.config import LocalAsset

    assets = []
    for name in ("tokenizer.json", "tokenizer_config.json", "config.json", "LICENSE"):
        data = (
            json.dumps({"chat_template": "<user>{{ messages[0].content }}</user>"}).encode()
            if name == "tokenizer_config.json"
            else b"{}"
        )
        path = tmp_path / name
        path.write_bytes(data)
        assets.append(
            LocalAsset(name=name, path=str(path), sha256=hashlib.sha256(data).hexdigest())
        )
    return p.model_copy(update={"model": p.model.model_copy(update={"assets": tuple(assets)})})


@pytest.mark.parametrize("fault", ["hash", "missing", "symlink", "directory", "template"])
def test_asset_integrity_failure_does_not_load_provider(tmp_path, fault):
    p = fake_assets(tmp_path, profile())
    path = tmp_path / "tokenizer.json"
    if fault == "hash":
        path.write_bytes(b"changed")
    elif fault == "missing":
        path.unlink()
    elif fault == "symlink":
        path.unlink()
        path.symlink_to(tmp_path / "config.json")
    elif fault == "directory":
        path.unlink()
        path.mkdir()
    else:
        p = p.model_copy(
            update={
                "model": p.model.model_copy(
                    update={
                        "assets": tuple(
                            a.model_copy(update={"name": "wrong"})
                            if a.name == "tokenizer_config.json"
                            else a
                            for a in p.model.assets
                        )
                    }
                )
            }
        )
    with pytest.raises(ModelError):
        verify_assets(p)


def test_old_or_tampered_compatibility_never_grants_readiness(tmp_path):
    p, _, identity = call_fixture()
    path = tmp_path / "READY.json"
    path.write_text(json.dumps({"version": "old", "status": "passed"}))
    with pytest.raises(ModelError):
        verify_compatibility(tmp_path, p, identity)


def test_owned_helper_timeout_cancel_and_overflow_are_reaped(tmp_path):
    import sys
    import threading

    p, unit, _ = call_fixture()
    cases = [
        ("timeout", "import time;time.sleep(30)", None, 0.15, "model_timeout"),
        ("overflow", "import os;os.write(1,b'x'*3000000)", None, 5, "helper_response_limit"),
        ("crash", "raise SystemExit(3)", None, 5, "model_worker_failed"),
    ]
    for _, script, event, seconds, expected in cases:
        probe = ModelProbe(command=(sys.executable, "-c", script))
        with pytest.raises(ModelError) as error:
            probe.run_unit(p, unit, deadline=time.monotonic() + seconds, cancelled=event)
        assert error.value.code == expected and error.value.receipt.reaped
    event = threading.Event()
    event.set()
    with pytest.raises(ModelError, match="model_cancelled"):
        ModelProbe().run_unit(p, unit, cancelled=event)


def test_counter_boundaries_use_full_wrapper_and_same_universe_repair():
    p, _, identity = call_fixture()
    result = boundary_checks(p, FakeTokenizer(), identity)
    assert result["generation_requests"] == 0
    assert [(c["safe_count"], c["rejected_count"]) for c in result["checks"]] == [
        (2000, 2001),
        (4096, 4097),
    ]
    unit = probe_unit("header", p, "same-universe")
    first = prepare_call(unit, p, FakeTokenizer(), identity)
    repair = prepare_call(
        unit, p, FakeTokenizer(), identity, repair_output=b"{", repair_kind="syntax"
    )
    assert first.prepared.unit == repair.prepared.unit
    assert first.prepared.evidence_sha256 == repair.prepared.evidence_sha256
    assert first.request_sha256 != repair.request_sha256


def literal_response(unit):
    values = {
        "header": ("ACME", "INV-26", "2026-10-21", "USD"),
        "table": ("Bolt", "2", "3.00", "6.00"),
        "totals": ("6.00", "0.00", "6.00"),
    }[unit.unit.kind]
    evidence = list(unit.content.evidence)

    def fields(group):
        result = []
        for role, text in zip(ROLES[unit.unit.kind], values, strict=True):
            source = (
                next(e for e in evidence if e.region_id in unit.content.groups[group])
                if unit.unit.kind == "table"
                else evidence[len(result)]
            )
            start = source.text.index(text)
            result.append(
                dict(
                    role=role,
                    status="extracted",
                    spans=[dict(id=source.handle, start=start, end=start + len(text))],
                )
            )
        return result

    return encoded(
        dict(fields=[], rows=[dict(group=n, fields=fields(n)) for n in range(2)])
        if unit.unit.kind == "table"
        else dict(fields=fields(0), rows=[])
    )


class FakeProbe:
    def __init__(self, *, failure=None):
        self.failure = failure
        self.calls = []
        self.identity = call_fixture()[2]
        self.worker = WorkerReceipt(
            pid=123456,
            returncode=0,
            elapsed_seconds=0.01,
            output_bytes=1,
            terminated=False,
            reaped=True,
        )

    def inspect(self, p, *, deadline):
        assert not self.calls
        return dict(
            result=self.identity.model_dump(mode="json"),
            receipt=self.worker.model_dump(mode="json"),
            events=[],
        )

    def invoke(self, request):
        assert request.operation == "boundaries"
        result = boundary_checks(
            request.profile, FakeTokenizer(), self.identity, prompt_revision=request.prompt_revision
        )
        return dict(result=result, receipt=self.worker.model_dump(mode="json"), events=[])

    def run_unit(self, p, unit, **kwargs):
        self.calls.append(unit)
        call = prepare_call(
            unit,
            p,
            FakeTokenizer(),
            self.identity,
            repair_output=kwargs["repair_output"],
            repair_kind=kwargs["repair_kind"],
            prompt_revision=kwargs.get("prompt_revision", "v1"),
        )
        events = [
            dict(event="prepared", call=call.model_dump(mode="json")),
            dict(event="generation_started"),
        ]
        if kwargs["cancel_on_started"] and self.failure != "inconclusive":
            raise ModelError(
                "model_cancelled",
                receipt=self.worker.model_copy(update={"returncode": -15, "terminated": True}),
                events=events,
            )
        if self.failure == "initial" and len(self.calls) == 1:
            raise ModelError("model_timeout", receipt=self.worker, events=events)
        response = valid_response(call)
        if len(self.calls) > 3:
            response["response"] = literal_response(unit)
        if call.prompt_revision == "quotes-v3":
            body = json.loads(response["response"])
            sources = {e.handle: e.text for e in unit.content.evidence}
            for fields in [body["fields"], *(r["fields"] for r in body["rows"])]:
                for field in fields:
                    field["quotes"] = [
                        dict(id=s["id"], text=sources[s["id"]][s["start"] : s["end"]])
                        for s in field.pop("spans")
                    ]
            response["response"] = encoded(body)
        transport, _ = service(
            p, generation=lambda _: httpx.Response(200, content=encoded(response).encode() + b"\n")
        )
        with ModelTransport(p, transport=transport) as client:
            result = client.generate(call, deadline=time.monotonic() + 5)
        return dict(
            result=dict(
                call=call.model_dump(mode="json"), generation=result.model_dump(mode="json")
            ),
            receipt=self.worker.model_dump(mode="json"),
            events=events,
        )


def test_finite_harness_retains_all_synthetic_calls_and_bound_receipt(tmp_path):
    p = profile()
    fake = FakeProbe()
    output = tmp_path / "probe"
    receipt = compatibility_probe(p, output, probe=fake)
    assert receipt["status"] == "passed", receipt["error_code"]
    assert len(fake.calls) == receipt["generation_requests"] == 8
    assert verify_compatibility(output, p, fake.identity) == receipt
    assert receipt["backend_compute_stop_confirmed"] is None
    assert receipt["approval_available"] is False and receipt["quality_gate"] == "not_assessed"
    with pytest.raises(FileExistsError):
        compatibility_probe(p, output, probe=fake)


@pytest.mark.parametrize(
    "failure,expected,count",
    [("initial", "model_timeout", 1), ("inconclusive", "cancellation_inconclusive", 8)],
)
def test_probe_preserves_failure_and_does_not_retry(tmp_path, failure, expected, count):
    p = profile()
    fake = FakeProbe(failure=failure)
    output = tmp_path / "probe"
    receipt = compatibility_probe(p, output, probe=fake)
    assert receipt["status"] == "failed" and receipt["error_code"] == expected
    assert len(fake.calls) == receipt["generation_requests"] == count
    assert (output / "units.json").is_file() and (output / "outcomes.json").is_file()
    with pytest.raises(ModelError):
        verify_compatibility(output, p, fake.identity)


@pytest.mark.parametrize(
    "fault", ["omitted", "altered", "lock", "identity", "outcome", "boundary", "worker", "repair"]
)
def test_saved_proof_requires_all_members_and_current_bindings(tmp_path, monkeypatch, fault):
    import extraction_workbench.adapters.ollama as mod

    p = profile()
    fake = FakeProbe()
    output = tmp_path / "probe"
    receipt = compatibility_probe(p, output, probe=fake)
    assert receipt["status"] == "passed"
    identity = fake.identity
    if fault == "omitted":
        receipt["files"].pop("header.json")
    elif fault == "altered":
        path = output / "header.json"
        path.chmod(0o600)
        path.write_bytes(b"{}")
    elif fault == "lock":
        original = mod.implementation_identity()
        monkeypatch.setattr(
            mod, "implementation_identity", lambda: {**original, "lock_sha256": "f" * 64}
        )
    elif fault == "identity":
        identity = identity.model_copy(update={"server_template_sha256": "f" * 64})
    else:
        name = {
            "outcome": "outcomes.json",
            "boundary": "boundaries.json",
            "worker": "header.json",
            "repair": "repair-origin.json",
        }[fault]
        path = output / name
        value = json.loads(path.read_bytes())
        if fault == "outcome":
            value[0]["unit_input_sha256"] = "f" * 64
        elif fault == "boundary":
            value["result"]["checks"][0]["safe_count"] = 1999
        elif fault == "worker":
            value["receipt"]["reaped"] = False
        else:
            value["prior_base64"] = ""
        data = encoded(value).encode()
        path.chmod(0o600)
        path.write_bytes(data)
        receipt["files"][name] = sha(data)
    path = output / "READY.json"
    path.chmod(0o600)
    path.write_text(encoded(receipt))
    with pytest.raises(ModelError, match="compatibility_record_mismatch"):
        verify_compatibility(output, p, identity)


@pytest.mark.parametrize("kind", ["header", "table", "totals"])
def test_synthetic_literals_are_independent_of_shape_validity(kind):
    p, _, identity = call_fixture()
    unit = probe_unit(kind, p, kind)
    call = prepare_call(unit, p, FakeTokenizer(), identity)
    response = valid_response(call)
    transport, _ = service(
        p, generation=lambda _: httpx.Response(200, content=encoded(response).encode())
    )
    with ModelTransport(p, transport=transport) as client:
        result = client.generate(call, deadline=time.monotonic() + 5)
    assert result.status == "passed"
    with pytest.raises(ModelError):
        check_literals(unit, result)


def test_client_disables_proxy_environment_and_redirects(monkeypatch):
    import extraction_workbench.adapters.ollama as mod

    original = httpx.Client
    seen = []

    def client(**kwargs):
        seen.append(kwargs)
        return original(**kwargs)

    monkeypatch.setattr(mod.httpx, "Client", client)
    p = profile()
    transport, _ = service(p)
    with ModelTransport(p, transport=transport):
        pass
    assert seen[0]["trust_env"] is False and seen[0]["follow_redirects"] is False
    assert seen[0]["base_url"] == "http://127.0.0.1:11434"


@pytest.mark.parametrize("extra", [0, 1])
def test_actual_byte_limit_ignores_false_or_absent_length(extra):
    p, unit, identity = call_fixture()
    call = prepare_call(unit, p, FakeTokenizer(), identity)
    data = encoded(valid_response(call)).encode()
    data += b" " * (p.limits.provider_response_bytes - len(data) + extra)
    transport, _ = service(
        p, generation=lambda _: httpx.Response(200, headers={"content-length": "1"}, content=data)
    )
    with ModelTransport(p, transport=transport) as client:
        result = client.generate(call, deadline=time.monotonic() + 5)
    assert result.status == ("passed" if extra == 0 else "failed")
    if extra:
        assert result.error_code == "response_limit_exceeded"


def test_native_counter_load_uses_only_verified_local_bytes(tmp_path, monkeypatch):
    import extraction_workbench.adapters.ollama as mod

    p = fake_assets(tmp_path, profile())
    seen = []

    class Backend:
        @classmethod
        def from_str(cls, text):
            seen.append(("load", text))
            return cls()

        def no_truncation(self):
            seen.append("no_truncation")

        def no_padding(self):
            seen.append("no_padding")

        def encode(self, text, *, add_special_tokens):
            assert add_special_tokens is False
            return type("Encoded", (), {"ids": [1, 2, 3]})()

    monkeypatch.setattr(mod.metadata, "version", lambda _: p.model.tokenizer_version)
    monkeypatch.setattr(
        mod.importlib, "import_module", lambda _: type("Module", (), {"Tokenizer": Backend})
    )
    counter = LocalTokenizer.load(p)
    assert counter.count("x") == 3 and counter.wrap("{{ unsafe }}") == "<user>{{ unsafe }}</user>"
    assert seen == [("load", "{}"), "no_truncation", "no_padding"]


def test_cancel_after_helper_starts_retains_prepared_event_and_reaps():
    import sys

    script = (
        "import sys,time;sys.stdin.buffer.read();"
        'print(\'{"event":"generation_started"}\',flush=True);time.sleep(30)'
    )
    p, unit, _ = call_fixture()
    with pytest.raises(ModelError) as error:
        ModelProbe(command=(sys.executable, "-c", script)).run_unit(p, unit, cancel_on_started=True)
    assert error.value.code == "model_cancelled"
    assert error.value.receipt.terminated and error.value.receipt.reaped
    assert error.value.events == [dict(event="generation_started")]


def test_owned_blocked_http_io_closes_on_cancel_without_stopping_server():
    import http.client
    import sys
    import threading
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    disconnected = threading.Event()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            self.send_response(200)
            if self.path == "/health":
                self.send_header("Content-Length", "2")
                self.end_headers()
                self.wfile.write(b"OK")
            else:
                self.end_headers()
                self.wfile.write(b"x")
                self.wfile.flush()
                self.connection.settimeout(5)
                if self.connection.recv(1) == b"":
                    disconnected.set()

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    port = server.server_address[1]
    script = (
        "import sys,http.client;sys.stdin.buffer.read();"
        f"c=http.client.HTTPConnection('127.0.0.1',{port});c.request('GET','/stall');r=c.getresponse();"
        'print(\'{"event":"generation_started"}\',flush=True);r.read()'
    )
    p, unit, _ = call_fixture()
    try:
        with pytest.raises(ModelError) as error:
            ModelProbe(command=(sys.executable, "-c", script)).run_unit(
                p, unit, cancel_on_started=True
            )
        assert error.value.code == "model_cancelled" and error.value.receipt.reaped
        assert disconnected.wait(2)
        client = http.client.HTTPConnection("127.0.0.1", port, timeout=2)
        client.request("GET", "/health")
        assert client.getresponse().read() == b"OK"
        client.close()
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def test_helper_ignoring_term_is_killed_and_reaped():
    import signal
    import sys

    script = "import signal,time;signal.signal(signal.SIGTERM,signal.SIG_IGN);time.sleep(30)"
    p, unit, _ = call_fixture()
    with pytest.raises(ModelError) as error:
        ModelProbe(command=(sys.executable, "-c", script)).run_unit(
            p, unit, deadline=time.monotonic() + 0.2
        )
    assert error.value.code == "model_timeout" and error.value.receipt.reaped
    assert error.value.receipt.returncode == -signal.SIGKILL


@pytest.mark.parametrize(
    "fault",
    ["timeout", "connection", "metadata_limit", "private_response", "identity", "counter_version"],
)
def test_other_failures_preserve_fixed_codes_and_no_private_text(monkeypatch, fault):
    import extraction_workbench.adapters.ollama as mod

    p, unit, identity = call_fixture()
    call = prepare_call(unit, p, FakeTokenizer(), identity)
    if fault == "counter_version":
        monkeypatch.setattr(mod.metadata, "version", lambda _: "wrong")
        with pytest.raises(ModelError, match="tokenizer_version_mismatch"):
            LocalTokenizer.load(p)
        return
    if fault == "identity":
        with pytest.raises(ModelError, match="model_identity_mismatch"):
            prepare_call(
                unit, p, FakeTokenizer(), identity.model_copy(update={"counting_sha256": "f" * 64})
            )
        return

    def handler(request):
        if fault == "timeout":
            raise httpx.ReadTimeout("fixture")
        if fault == "connection":
            raise httpx.ConnectError("fixture")
        if fault == "metadata_limit":
            return httpx.Response(200, content=b"x" * (p.limits.provider_response_bytes + 1))
        response = valid_response(call)
        response["response"] = "<think>PRIVATE SENTINEL</think>{}"
        return httpx.Response(200, content=encoded(response).encode())

    with ModelTransport(p, transport=httpx.MockTransport(handler)) as client:
        if fault == "metadata_limit":
            with pytest.raises(ModelError, match="response_limit_exceeded"):
                client.identify(FakeTokenizer(), deadline=time.monotonic() + 5)
        else:
            result = client.generate(call, deadline=time.monotonic() + 5)
            assert (
                result.error_code
                == {
                    "timeout": "model_timeout",
                    "connection": "model_unavailable",
                    "private_response": "unexpected_reasoning",
                }[fault]
            )
            assert "PRIVATE SENTINEL" not in result.model_dump_json()


def test_equal_printed_amounts_do_not_make_roles_interchangeable():
    p, _, identity = call_fixture()
    unit = probe_unit("totals", p, "equal-amounts")
    call = prepare_call(unit, p, FakeTokenizer(), identity)
    response = valid_response(call)
    body = json.loads(literal_response(unit))
    body["fields"][2]["spans"] = body["fields"][0]["spans"]
    response["response"] = encoded(body)
    transport, _ = service(
        p, generation=lambda _: httpx.Response(200, content=encoded(response).encode())
    )
    with ModelTransport(p, transport=transport) as client:
        result = client.generate(call, deadline=time.monotonic() + 5)
    assert result.status == "passed"
    with pytest.raises(ModelError, match="model_incompatible"):
        check_literals(unit, result)


def test_private_marker_split_across_provider_chunks_is_not_retained():
    p, unit, identity = call_fixture()
    call = prepare_call(unit, p, FakeTokenizer(), identity)
    body = b"\n".join(
        encoded(dict(model=identity.model_tag, response=t, done=False)).encode()
        for t in ("<", "thi", "nk>PRIVATE SENTINEL")
    )
    transport, _ = service(p, generation=lambda _: httpx.Response(200, content=body))
    with ModelTransport(p, transport=transport) as client:
        result = client.generate(call, deadline=time.monotonic() + 5)
    assert result.error_code == "unexpected_reasoning"
    assert result.response is None and result.wire_base64 is None
    assert "PRIVATE" not in result.model_dump_json()


def test_explicit_offset_revision_preserves_v1_bytes_and_frozen_contract():
    from extraction_workbench.provider_contracts import prepare_request, prompt_template

    p, unit, identity = call_fixture()
    assert (
        sha(prompt_template("v1", "initial"))
        == "8d7204fa4bdf901848cf8abd21793ce75dc375b7dde5704859777b3e8140d9c8"
    )
    assert (
        sha(prompt_template("v1", "repair"))
        == "034c5153dfe21e508c5655e2d40bbb207c507556a1cb7fe162d64a6ab50fcaaa"
    )
    initial = prepare_call(unit, p, FakeTokenizer(), identity)
    explicit = prepare_call(unit, p, FakeTokenizer(), identity, prompt_revision="v1")
    revised = prepare_call(unit, p, FakeTokenizer(), identity, prompt_revision="offsets-v2")
    assert initial == explicit
    assert revised.prompt_revision == "offsets-v2"
    assert revised.prepared.unit == initial.prepared.unit
    assert revised.prepared.schema_sha256 == initial.prepared.schema_sha256
    assert revised.prepared.evidence_sha256 == initial.prepared.evidence_sha256
    assert revised.request_sha256 != initial.request_sha256
    assert revised.prepared.template_sha256 == sha(prompt_template("offsets-v2", "initial"))
    assert revised.sent_prompt_tokens > initial.sent_prompt_tokens
    assert revised.sent_prompt_tokens == FakeTokenizer().count(revised.body["prompt"])
    assert (
        revised.prepared.output_reserve_tokens == 1024
        and revised.body["options"] == initial.body["options"]
    )
    repaired = prepare_call(
        unit,
        p,
        FakeTokenizer(),
        identity,
        prompt_revision="offsets-v2",
        repair_output=b"{",
        repair_kind="syntax",
    )
    assert repaired.prepared.unit == revised.prepared.unit
    assert repaired.prepared.template_sha256 == sha(prompt_template("offsets-v2", "repair"))
    assert repaired.prepared.phase == "repair"
    default = prepare_request(
        unit, p, count_tokens=FakeTokenizer().count, counting_sha256="a" * 64, verified_overhead=3
    )
    assert default == initial.prepared


@pytest.mark.parametrize("revision", ["", "../extract-v1.jinja", "offsets-v3", None, 1, []])
def test_unknown_prompt_revision_fails_before_provider(revision):
    p, unit, identity = call_fixture()
    with pytest.raises(ModelError, match="invalid_prompt_revision"):
        prepare_call(unit, p, FakeTokenizer(), identity, prompt_revision=revision)


def test_revised_boundary_checks_and_receipt_bind_selected_revision(tmp_path):
    p, _, identity = call_fixture()
    checks = boundary_checks(p, FakeTokenizer(), identity, prompt_revision="offsets-v2")
    assert checks["prompt_revision"] == "offsets-v2"
    assert [(c["safe_count"], c["rejected_count"]) for c in checks["checks"]] == [
        (2000, 2001),
        (4096, 4097),
    ]
    output = tmp_path / "revised"
    fake = FakeProbe()
    receipt = compatibility_probe(p, output, probe=fake, prompt_revision="offsets-v2")
    assert receipt["status"] == "passed", receipt["error_code"]
    assert receipt["prompt_revision"] == "offsets-v2"
    assert verify_compatibility(output, p, identity, prompt_revision="offsets-v2") == receipt
    with pytest.raises(ModelError):
        verify_compatibility(output, p, identity)
    result = json.loads((output / "header.json").read_bytes())
    assert result["result"]["call"]["prompt_revision"] == "offsets-v2"
    origin = json.loads((output / "repair-origin.json").read_bytes())
    assert origin["prompt_revision"] == "offsets-v2"


def test_revision_tampering_rejected_before_generation():
    p, unit, identity = call_fixture()
    call = prepare_call(unit, p, FakeTokenizer(), identity, prompt_revision="offsets-v2")
    transport, seen = service(p)
    with ModelTransport(p, transport=transport) as client:
        with pytest.raises(ModelError):
            client.generate(
                call.model_copy(update={"prompt_revision": "v1"}), deadline=time.monotonic() + 1
            )
    assert not seen


def test_revision_reaches_owned_helper_and_worker_preparation(monkeypatch):
    import extraction_workbench.adapters.ollama as mod

    p, unit, identity = call_fixture()
    requests = []

    def invoke(request, **kwargs):
        requests.append(request)
        return {}

    engine = ModelProbe()
    monkeypatch.setattr(engine, "invoke", invoke)
    engine.run_unit(p, unit, prompt_revision="offsets-v2")
    assert requests[0].prompt_revision == "offsets-v2"
    monkeypatch.setattr(
        mod.LocalTokenizer, "load", classmethod(lambda cls, profile: FakeTokenizer())
    )

    class Transport:
        def __init__(self, profile):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def identify(self, *args, **kwargs):
            return identity

        def generate(self, call, **kwargs):
            assert call.prompt_revision == "offsets-v2"
            kwargs["on_started"]()
            return type("Result", (), {"model_dump": lambda self, **kwargs: {}})()

    monkeypatch.setattr(mod, "ModelTransport", Transport)
    events = []
    result = mod._perform(requests[0], events.append)
    assert result["call"]["prompt_revision"] == "offsets-v2"
    assert events[0]["call"]["prompt_revision"] == "offsets-v2"


def test_offset_examples_are_unrelated_to_probe_answers_and_use_character_indices():
    from extraction_workbench.provider_contracts import prompt_template

    for phase in ("initial", "repair"):
        text = prompt_template("offsets-v2", phase).decode()
        assert "Code: ZX-8" in text and "[6:10]" in text
        assert "Tag: Åβ" in text and "[5:7]" in text
        assert "zero-based" in text and "exclusive" in text
        for answer in ("ACME", "INV-26", "2026-10-21", "USD", "Bolt", "3.00", "6.00"):
            assert answer not in text


@pytest.mark.parametrize("revision", ["v1", "offsets-v2", "quotes-v3"])
def test_cli_revision_is_explicit_and_default_is_v1(tmp_path, monkeypatch, capsys, revision):
    import extraction_workbench.adapters.ollama as mod

    seen = []

    def probe(profile, output, *, prompt_revision, source_revision="unlabelled-v1"):
        seen.append(prompt_revision)
        return dict(status="failed", error_code="synthetic_fixture")

    monkeypatch.setattr(mod, "compatibility_probe", probe)
    args = [
        "probe",
        "--config",
        str(ROOT / "configs/extract-model.toml"),
        "--output",
        str(tmp_path / "probe"),
    ]
    if revision != "v1":
        args += ["--prompt-revision", revision]
    assert mod.main(args) == 1
    assert seen == [revision]
    assert json.loads(capsys.readouterr().out)["error_code"] == "synthetic_fixture"


def test_unknown_probe_revision_creates_no_output_or_calls(tmp_path):
    fake = FakeProbe()
    output = tmp_path / "invalid"
    with pytest.raises(ModelError, match="invalid_prompt_revision"):
        compatibility_probe(profile(), output, probe=fake, prompt_revision="../custom")
    assert not output.exists() and not fake.calls


def test_revised_probe_stops_on_semantic_failure_and_retains_revision(tmp_path):
    class WrongLiteral(FakeProbe):
        def run_unit(self, p, unit, **kwargs):
            result = super().run_unit(p, unit, **kwargs)
            if len(self.calls) == 4:
                generation = result["result"]["generation"]
                body = json.loads(generation["response"])
                body["fields"][0]["spans"][0].update(start=0, end=4)
                generation["response"] = encoded(body)
            return result

    fake = WrongLiteral()
    output = tmp_path / "failed"
    receipt = compatibility_probe(profile(), output, probe=fake, prompt_revision="offsets-v2")
    assert receipt["status"] == "failed" and receipt["error_code"] == "model_incompatible"
    assert receipt["generation_requests"] == 4 and len(fake.calls) == 4
    assert receipt["prompt_revision"] == "offsets-v2"
    assert len(json.loads((output / "outcomes.json").read_bytes())) == 4
    assert not (output / "repair-origin.json").exists()


def test_quote_request_schema_full_count_and_same_universe_repair():
    from extraction_workbench.provider_contracts import prompt_template, quote_schema

    p, unit, identity = call_fixture()
    call = prepare_call(unit, p, FakeTokenizer(), identity, prompt_revision="quotes-v3")
    repair = prepare_call(
        unit,
        p,
        FakeTokenizer(),
        identity,
        prompt_revision="quotes-v3",
        repair_output=b"{",
        repair_kind="syntax",
    )
    assert call.body["format"] == quote_schema(unit)
    assert call.prepared.schema_sha256 == sha(encoded(call.body["format"]))
    assert call.sent_prompt_tokens == FakeTokenizer().count(call.body["prompt"])
    assert (
        call.prepared.unit == repair.prepared.unit and call.body["format"] == repair.body["format"]
    )
    assert call.prepared.template_sha256 == sha(prompt_template("quotes-v3", "initial"))
    assert repair.prepared.template_sha256 == sha(prompt_template("quotes-v3", "repair"))
    assert call.prepared.output_reserve_tokens == 1024
    assert quote_schema(unit)["$defs"]["QuotedSpan"]["properties"]["id"]["enum"] == [
        e.handle for e in unit.content.evidence
    ]


def test_quote_probe_records_raw_and_host_results_with_hash_bound_readback(tmp_path):
    p = profile()
    fake = FakeProbe()
    output = tmp_path / "quotes"
    receipt = compatibility_probe(p, output, probe=fake, prompt_revision="quotes-v3")
    assert receipt["status"] == "passed", receipt["error_code"]
    assert receipt["prompt_revision"] == "quotes-v3" and receipt["generation_requests"] == 8
    result = json.loads((output / "header.json").read_bytes())["result"]
    generation = result["generation"]
    raw = json.loads(generation["response"])
    anchored = generation["anchoring"]
    assert "quotes" in raw["fields"][0] and "spans" not in raw["fields"][0]
    assert "spans" in anchored["proposal"]["fields"][0]
    assert anchored["raw_response_sha256"] == sha(generation["response"])
    assert (
        anchored["unit_input_sha256"] == result["call"]["prepared"]["unit"]["unit"]["input_sha256"]
    )
    assert verify_compatibility(output, p, fake.identity, prompt_revision="quotes-v3") == receipt
    with pytest.raises(ModelError):
        verify_compatibility(output, p, fake.identity, prompt_revision="offsets-v2")


@pytest.mark.parametrize("fault", ["foreign", "absent", "repeated", "numeric"])
def test_quote_response_rejections_are_retained_without_anchoring(fault):
    p, _, identity = call_fixture()
    unit = probe_unit(
        "header",
        p,
        "bad-quote",
        texts=("Code ZX-8 / ZX-8" if fault == "repeated" else "Code ZX-8",),
    )
    call = prepare_call(unit, p, FakeTokenizer(), identity, prompt_revision="quotes-v3")
    fields = [dict(role=r, status="missing", quotes=[]) for r in unit.unit.expected_roles]
    quote = dict(
        id="s0" if fault == "foreign" else "e0", text="ABSENT" if fault == "absent" else "ZX-8"
    )
    if fault == "numeric":
        quote["start"] = 0
    fields[0] = dict(role=fields[0]["role"], status="extracted", quotes=[quote])
    value = valid_response(call)
    value["response"] = encoded(dict(fields=fields, rows=[]))
    transport, _ = service(
        p, generation=lambda _: httpx.Response(200, content=encoded(value).encode())
    )
    with ModelTransport(p, transport=transport) as client:
        result = client.generate(call, deadline=time.monotonic() + 5)
    assert result.status == "failed" and result.anchoring is None
    assert result.error_code == (
        "invalid_model_output" if fault == "numeric" else "invalid_evidence"
    )
    assert result.response == value["response"]


def test_quotes_full_context_and_evidence_limits_include_dynamic_schema():
    p, _, identity = call_fixture()
    checks = boundary_checks(p, FakeTokenizer(), identity, prompt_revision="quotes-v3")
    assert [(c["safe_count"], c["rejected_count"]) for c in checks["checks"]] == [
        (2000, 2001),
        (4096, 4097),
    ]


def test_quote_anchor_tampering_is_recomputed_from_raw_and_source(tmp_path):
    p = profile()
    fake = FakeProbe()
    output = tmp_path / "quotes"
    receipt = compatibility_probe(p, output, probe=fake, prompt_revision="quotes-v3")
    assert receipt["status"] == "passed"
    path = output / "calibration-ascii.json"
    result = json.loads(path.read_bytes())
    anchored = result["result"]["generation"]["anchoring"]
    anchored["unit_input_sha256"] = "f" * 64
    data = encoded(result).encode()
    path.chmod(0o600)
    path.write_bytes(data)
    receipt["files"][path.name] = sha(data)
    ready = output / "READY.json"
    ready.chmod(0o600)
    ready.write_text(encoded(receipt))
    with pytest.raises(ModelError, match="compatibility_record_mismatch"):
        verify_compatibility(output, p, fake.identity, prompt_revision="quotes-v3")


def test_unique_quote_location_does_not_certify_field_meaning():
    p, _, identity = call_fixture()
    unit = probe_unit("header", p, "wrong-quote-role")
    call = prepare_call(unit, p, FakeTokenizer(), identity, prompt_revision="quotes-v3")
    body = dict(
        fields=[
            dict(role=r, status="extracted", quotes=[dict(id=f"e{n}", text=text)])
            for n, (r, text) in enumerate(
                zip(ROLES["header"], ("Vendor", "INV-26", "2026-10-21", "USD"), strict=True)
            )
        ],
        rows=[],
    )
    value = valid_response(call)
    value["response"] = encoded(body)
    transport, _ = service(
        p, generation=lambda _: httpx.Response(200, content=encoded(value).encode())
    )
    with ModelTransport(p, transport=transport) as client:
        result = client.generate(call, deadline=time.monotonic() + 5)
    assert result.status == "passed" and result.anchoring.proposal.fields[0].spans[0].start == 0
    with pytest.raises(ModelError, match="model_incompatible"):
        check_literals(unit, result)


def test_quote_body_schema_cannot_be_replaced_with_legacy_schema():
    from extraction_workbench.provider_contracts import compact_schema

    p, unit, identity = call_fixture()
    call = prepare_call(unit, p, FakeTokenizer(), identity, prompt_revision="quotes-v3")
    body = {**call.body, "format": compact_schema(unit.unit.kind)}
    forged = call.model_copy(update={"body": body, "request_sha256": sha(encoded(body))})
    transport, seen = service(p)
    with ModelTransport(p, transport=transport) as client:
        with pytest.raises(ModelError):
            client.generate(forged, deadline=time.monotonic() + 5)
    assert not seen


def test_source_revision_preserves_original_units_and_changes_only_table():
    from extraction_workbench.adapters.ollama import probe_units, source_manifest

    p = profile()
    original = probe_units(p)
    labelled = probe_units(p, source_revision="labelled-table-v2")
    assert original == probe_units(p, source_revision="unlabelled-v1")
    assert (
        sha(encoded({n: u.model_dump(mode="json") for n, u in original.items()}))
        == "038c3dafc33b99c65d08838389c779acb64f607bf222727d93ae34c85b70c668"
    )
    for name in original:
        if name != "table":
            assert original[name] == labelled[name]
    a, b = original["table"], labelled["table"]
    assert (
        a.unit.input_sha256 != b.unit.input_sha256
        and a.content.source_sha256 != b.content.source_sha256
    )
    assert a.unit.unit_id != b.unit.unit_id
    assert a.unit.expected_roles == b.unit.expected_roles
    assert [e.text for e in a.content.evidence] == ["Bolt 2 3.00 6.00"] * 2
    assert [e.text for e in b.content.evidence] == [
        "Description: Bolt | Quantity: 2 | Unit price: 3.00 | Line total: 6.00"
    ] * 2
    assert len(b.content.groups) == 2 and b.content.groups[0] != b.content.groups[1]
    manifest = source_manifest(labelled, "labelled-table-v2")
    assert manifest["source_revision"] == "labelled-table-v2"
    assert manifest["unit_input_sha256"]["table"] == b.unit.input_sha256


@pytest.mark.parametrize("revision", ["", "../fixture", "labelled-v3", None, []])
def test_unknown_source_revision_creates_no_output_or_calls(tmp_path, revision):
    fake = FakeProbe()
    output = tmp_path / "invalid"
    with pytest.raises(ModelError, match="invalid_probe_source_revision"):
        compatibility_probe(
            profile(), output, probe=fake, prompt_revision="quotes-v3", source_revision=revision
        )
    assert not output.exists() and not fake.calls


def test_labelled_source_proof_is_explicit_and_cannot_certify_unlabelled(tmp_path):
    p = profile()
    fake = FakeProbe()
    output = tmp_path / "labelled"
    receipt = compatibility_probe(
        p, output, probe=fake, prompt_revision="quotes-v3", source_revision="labelled-table-v2"
    )
    assert receipt["status"] == "passed", receipt["error_code"]
    assert receipt["generation_requests"] == 8 and receipt["source_revision"] == "labelled-table-v2"
    assert "sources.json" in receipt["files"]
    assert (
        verify_compatibility(
            output,
            p,
            fake.identity,
            prompt_revision="quotes-v3",
            source_revision="labelled-table-v2",
        )
        == receipt
    )
    with pytest.raises(ModelError):
        verify_compatibility(output, p, fake.identity, prompt_revision="quotes-v3")
    result = json.loads((output / "table.json").read_bytes())
    assert (
        result["result"]["generation"]["anchoring"]["proposal"]["rows"][0]["fields"][0]["spans"][0][
            "start"
        ]
        == 13
    )


@pytest.mark.parametrize("fault", ["units", "source_revision", "manifest"])
def test_source_proof_recomputes_declared_frozen_units(tmp_path, fault):
    p = profile()
    fake = FakeProbe()
    output = tmp_path / "labelled"
    receipt = compatibility_probe(
        p, output, probe=fake, prompt_revision="quotes-v3", source_revision="labelled-table-v2"
    )
    assert receipt["status"] == "passed"
    if fault == "source_revision":
        receipt["source_revision"] = "unlabelled-v1"
    else:
        name = "units.json" if fault == "units" else "sources.json"
        path = output / name
        value = json.loads(path.read_bytes())
        if fault == "units":
            value["table"] = fake.calls[0].model_dump(mode="json")
        else:
            value["unit_input_sha256"]["table"] = "f" * 64
        data = encoded(value).encode()
        path.chmod(0o600)
        path.write_bytes(data)
        receipt["files"][name] = sha(data)
    ready = output / "READY.json"
    ready.chmod(0o600)
    ready.write_text(encoded(receipt))
    with pytest.raises(ModelError):
        verify_compatibility(
            output,
            p,
            fake.identity,
            prompt_revision="quotes-v3",
            source_revision="labelled-table-v2",
        )


def test_labelled_source_counting_counts_new_text_and_preserves_schema_literals():
    from extraction_workbench.adapters.ollama import probe_units

    p, _, identity = call_fixture()
    first = prepare_call(
        probe_units(p)["table"], p, FakeTokenizer(), identity, prompt_revision="quotes-v3"
    )
    second = prepare_call(
        probe_units(p, source_revision="labelled-table-v2")["table"],
        p,
        FakeTokenizer(),
        identity,
        prompt_revision="quotes-v3",
    )
    assert second.sent_prompt_tokens > first.sent_prompt_tokens
    assert second.sent_prompt_tokens == FakeTokenizer().count(second.body["prompt"])
    assert (
        second.body["format"] == first.body["format"]
        and second.body["options"] == first.body["options"]
    )
    assert second.prepared.evidence_sha256 != first.prepared.evidence_sha256


@pytest.mark.parametrize("revision", ["unlabelled-v1", "labelled-table-v2"])
def test_cli_source_selection_is_explicit_and_default_preserved(
    tmp_path, monkeypatch, capsys, revision
):
    import extraction_workbench.adapters.ollama as mod

    seen = []

    def probe(profile, output, *, prompt_revision, source_revision):
        seen.append((prompt_revision, source_revision))
        return dict(status="failed")

    monkeypatch.setattr(mod, "compatibility_probe", probe)
    args = [
        "probe",
        "--config",
        str(ROOT / "configs/extract-model.toml"),
        "--output",
        str(tmp_path / "probe"),
        "--prompt-revision",
        "quotes-v3",
    ]
    if revision != "unlabelled-v1":
        args += ["--source-revision", revision]
    assert mod.main(args) == 1 and seen == [("quotes-v3", revision)]


def test_labelled_source_does_not_trim_overinclusive_description_or_retry(tmp_path):
    from extraction_workbench.adapters.ollama import PreparedCall

    class Overinclusive(FakeProbe):
        def run_unit(self, p, unit, **kwargs):
            result = super().run_unit(p, unit, **kwargs)
            if len(self.calls) == 5:
                call = PreparedCall.model_validate_json(encoded(result["result"]["call"]))
                body = json.loads(result["result"]["generation"]["response"])
                for row in body["rows"]:
                    row["fields"][0]["quotes"][0]["text"] = "Bolt | Quantity: 2"
                response = valid_response(call)
                response["response"] = encoded(body)
                transport, _ = service(
                    p,
                    generation=lambda _: httpx.Response(
                        200, content=encoded(response).encode() + b"\n"
                    ),
                )
                with ModelTransport(p, transport=transport) as client:
                    generation = client.generate(call, deadline=time.monotonic() + 5)
                result["result"]["generation"] = generation.model_dump(mode="json")
            return result

    fake = Overinclusive()
    output = tmp_path / "overinclusive"
    receipt = compatibility_probe(
        profile(),
        output,
        probe=fake,
        prompt_revision="quotes-v3",
        source_revision="labelled-table-v2",
    )
    assert receipt["status"] == "failed" and receipt["error_code"] == "model_incompatible"
    assert len(fake.calls) == receipt["generation_requests"] == 5
    saved = json.loads((output / "table.json").read_bytes())["result"]["generation"]
    raw = json.loads(saved["response"])
    assert raw["rows"][0]["fields"][0]["quotes"][0]["text"] == "Bolt | Quantity: 2"
    assert not (output / "totals.json").exists()
