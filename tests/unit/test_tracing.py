"""Trace privacy, provenance and persistence checks with synthetic local records."""

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from pydantic import ValidationError

from extraction_workbench.artifacts import ArtifactStore
from extraction_workbench.contracts import (
    Attempt,
    Document,
    Failure,
    MappingUnit,
    ModelCall,
    PageObservation,
    SourceObject,
    Usage,
    VersionIdentity,
)
from extraction_workbench.storage import Journal, journal_engine
from extraction_workbench.tracing import TraceError, TraceRecorder, build_manifest, safe_event_json

ROOT = Path(__file__).resolve().parents[2]


def identities():
    return tuple(
        VersionIdentity(
            component=name,
            version="synthetic-v1",
            content_sha256=("b" if name == "configuration" else "f" if name == "schema" else "a")
            * 64,
        )
        for name in ("code", "lock", "configuration", "schema", "normalizer")
    )


def model_identities():
    return tuple(
        VersionIdentity(component=name, version="synthetic-v1", content_sha256=digest * 64)
        for name, digest in (("provider", "c"), ("model", "d"), ("tokenizer", "e"), ("prompt", "e"))
    )


class Clock:
    value = 100.0

    def __call__(self):
        return self.value


@pytest.fixture
def trace(tmp_path):
    engine = journal_engine(tmp_path / "journal.sqlite")
    config = Config(str(ROOT / "alembic.ini"))
    with engine.begin() as connection:
        config.attributes["connection"] = connection
        command.upgrade(config, "head")
    journal = Journal(engine)
    clock = Clock()
    logs = []
    with ArtifactStore(tmp_path / "artifacts", create=True) as files:
        original = files.put(
            (b"synthetic source",), kind="original", media_type="application/pdf", max_bytes=100
        )

        def verify(record):
            return files.read_bytes(
                record.artifact_id, lookup=lambda identity: record, max_bytes=100
            )

        source = SourceObject(
            content_sha256=original.content_sha256,
            byte_count=original.byte_count,
            detected_media_type="application/pdf",
            artifact_id=original.artifact_id,
            page_count=2,
        )
        doc = Document(
            document_id=uuid4(),
            source_sha256=source.content_sha256,
            original_filename="PRIVATE_FILENAME.pdf",
            created_at=datetime(2026, 10, 19, tzinfo=UTC),
        )
        journal.add_document(source, doc, original, verify=verify)
        attempt = Attempt(
            attempt_id=uuid4(),
            document_id=doc.document_id,
            retry_of_attempt_id=None,
            profile_id="synthetic-model",
            configuration_sha256="b" * 64,
            version_manifest=build_manifest(identities() + model_identities(), mode="model"),
            state="created",
            started_at=None,
            finished_at=None,
            reason=None,
        )
        journal.create_attempt(attempt)
        journal.update_attempt(
            Attempt.model_validate(
                {**attempt.model_dump(), "state": "running", "started_at": doc.created_at}
            )
        )
        recorder = TraceRecorder(journal, files, attempt.attempt_id, clock=clock, log=logs.append)
        yield recorder, journal, files, clock, logs, attempt
    engine.dispose()


def unit(trace):
    _, journal, _, _, _, attempt = trace
    page = PageObservation(
        observation_id=uuid4(),
        attempt_id=attempt.attempt_id,
        page_number=1,
        state="pending",
        method=None,
        routing_signals=None,
        geometry=None,
        text=None,
        regions=(),
        tokens=(),
        source_artifact_ids=(),
        error=None,
    )
    journal.save_page(page)
    record = MappingUnit(
        unit_id=uuid4(),
        attempt_id=attempt.attempt_id,
        primary_page=1,
        page_numbers=(1,),
        kind="header",
        expected_roles=("vendor_name",),
        primary_region_ids=(uuid4(),),
        primary_token_ids=(),
        context_token_ids=(),
        input_sha256="c" * 64,
        state="pending",
        error=None,
    )
    journal.save_unit(record)
    journal.save_unit(MappingUnit.model_validate({**record.model_dump(), "state": "mapping"}))
    return record


def failure(trace, *, unit_id=None, code="invalid_model_output"):
    attempt = trace[-1]
    return Failure(
        code=code,
        message="PRIVATE_DOCUMENT SECRET_TOKEN PRIVATE_REASONING",
        stage="SECRET_STAGE",
        document_id=attempt.document_id,
        attempt_id=attempt.attempt_id,
        page_number=1 if unit_id else None,
        unit_id=unit_id,
        limit_name="PRIVATE_LIMIT",
        configured_limit=12,
        observed_value=13,
        retryable=False,
    )


def test_manifest_identity_is_canonical_frozen_and_changes_with_versions():
    first = build_manifest(identities())
    assert first == build_manifest(tuple(reversed(identities())))
    assert len(first.pipeline_id) == 64
    changed = identities()[:-1] + (
        VersionIdentity(component="normalizer", version="synthetic-v2", content_sha256=None),
    )
    assert build_manifest(changed).pipeline_id != first.pipeline_id
    assert {x.component for x in first.identities} == {x.component for x in identities()} | {
        "manifest"
    }
    with pytest.raises(ValidationError, match="frozen_instance"):
        first.pipeline_id = "f" * 64


@pytest.mark.parametrize("missing", ["code", "lock", "configuration", "schema", "normalizer"])
def test_manifest_rejects_missing_required_identities(missing):
    with pytest.raises(TraceError):
        build_manifest(tuple(value for value in identities() if value.component != missing))


def test_model_ocr_and_evaluation_require_their_applicable_identities():
    extras = tuple(
        VersionIdentity(component=name, version="synthetic", content_sha256="c" * 64)
        for name in ("provider", "model", "tokenizer", "prompt", "ocr", "dataset")
    )
    with pytest.raises(TraceError):
        build_manifest(identities(), mode="model", use_ocr=True, evaluation=True)
    manifest = build_manifest(identities() + extras, mode="model", use_ocr=True, evaluation=True)
    assert len(manifest.identities) == 12
    for omitted in extras:
        with pytest.raises(TraceError):
            build_manifest(
                identities() + tuple(x for x in extras if x != omitted),
                mode="model",
                use_ocr=True,
                evaluation=True,
            )


def test_duplicate_unknown_and_unhashed_configuration_are_rejected():
    for entries in (
        identities() + (identities()[0],),
        identities()
        + (VersionIdentity(component="SECRET_COMPONENT", version="secret", content_sha256=None),),
        tuple(
            VersionIdentity(component=x.component, version=x.version, content_sha256=None)
            if x.component == "configuration"
            else x
            for x in identities()
        ),
    ):
        with pytest.raises(TraceError) as caught:
            build_manifest(entries)
        assert "SECRET" not in str(caught.value)


def test_event_order_monotonic_elapsed_and_explicit_origin_on_reopen(trace):
    recorder, journal, files, clock, logs, attempt = trace
    clock.value = 101.0
    first = recorder.emit("observation", "started", page_number=None)
    clock.value = 103.5
    second = recorder.emit("observation", "succeeded")
    assert (first.sequence, second.sequence) == (0, 1)
    assert (first.elapsed_seconds, second.elapsed_seconds) == (1.0, 3.5)
    assert journal.events(attempt.attempt_id) == (first, second)
    with pytest.raises(TraceError, match="trace_origin_required"):
        TraceRecorder(journal, files, attempt.attempt_id, clock=clock)
    reopened = TraceRecorder(journal, files, attempt.attempt_id, clock=clock, origin=100.0)
    clock.value = 104.0
    assert reopened.emit("inspection", "succeeded").sequence == 2
    assert len(logs) == 2


@pytest.mark.parametrize("value", [99.0, float("inf"), float("nan"), True])
def test_invalid_or_backward_clock_never_writes_an_event(trace, value):
    recorder, journal, _, clock, logs, attempt = trace
    clock.value = value
    with pytest.raises(TraceError):
        recorder.emit("observation", "started")
    assert journal.events(attempt.attempt_id) == ()
    assert logs == []


def test_clock_cannot_move_backwards_after_an_event(trace):
    recorder, journal, _, clock, _, attempt = trace
    clock.value = 105.0
    recorder.emit("observation", "started")
    clock.value = 104.0
    with pytest.raises(TraceError):
        recorder.emit("observation", "succeeded")
    assert len(journal.events(attempt.attempt_id)) == 1


def test_logs_and_persisted_events_exclude_private_input_and_diagnostics(trace):
    recorder, journal, _, _, logs, attempt = trace
    private = recorder.store_artifact(
        (b"PRIVATE_DOCUMENT SECRET_TOKEN PRIVATE_REASONING",),
        kind="model_response",
        media_type="text/plain",
        max_bytes=100,
    )
    event_record = recorder.emit(
        "model", "failed", error=failure(trace), artifact_ids=(private.artifact_id,)
    )
    persisted = journal.events(attempt.attempt_id)[0]
    for output in (logs[0], safe_event_json(event_record), persisted.model_dump_json()):
        for secret in (
            "PRIVATE_DOCUMENT",
            "SECRET_TOKEN",
            "PRIVATE_REASONING",
            "PRIVATE_FILENAME",
            "PRIVATE_LIMIT",
            "SECRET_STAGE",
        ):
            assert secret not in output
    assert event_record.error.limit_name is None
    assert recorder.read_artifact(private.artifact_id, max_bytes=100).startswith(
        b"PRIVATE_DOCUMENT"
    )
    assert private.artifact_id.hex not in logs[0]  # JSON uses canonical hyphenated IDs.
    assert str(private.artifact_id) in logs[0]


def test_safe_formatter_drops_even_forged_free_text_details(trace):
    recorder = trace[0]
    record = recorder.emit("inspection", "started")
    forged = record.model_copy(update={"details": ("SECRET_TOKEN",), "stage": "PRIVATE_DOCUMENT"})
    rendered = safe_event_json(forged)
    assert "SECRET_TOKEN" not in rendered
    assert "PRIVATE_DOCUMENT" not in rendered


def test_manifest_is_preserved_as_a_scoped_private_artifact(trace):
    recorder, _, _, _, logs, attempt = trace
    record = recorder.store_manifest(max_bytes=10_000)
    payload = recorder.read_artifact(record.artifact_id, max_bytes=10_000)
    assert json.loads(payload)["pipeline_id"] == attempt.version_manifest.pipeline_id
    assert hashlib.sha256(payload).hexdigest() == record.content_sha256
    assert logs == []


def test_foreign_artifact_scope_is_rejected_and_corruption_is_detected(trace, tmp_path):
    recorder, journal, files, clock, logs, attempt = trace
    record = recorder.store_artifact(
        (b"private",), kind="trace_diagnostic", media_type="text/plain", max_bytes=10
    )
    foreign_doc = Document(
        document_id=uuid4(),
        source_sha256=journal.get_document(attempt.document_id).source_sha256,
        original_filename="other.pdf",
        created_at=datetime(2026, 10, 19, tzinfo=UTC),
    )
    source = journal.get_source(foreign_doc.source_sha256)
    original = journal.get_artifact(source.artifact_id)
    journal.add_document(
        source,
        foreign_doc,
        original,
        verify=lambda a: files.read_bytes(a.artifact_id, lookup=lambda identity: a, max_bytes=100),
    )
    other = Attempt.model_validate(
        {**attempt.model_dump(), "attempt_id": uuid4(), "document_id": foreign_doc.document_id}
    )
    journal.create_attempt(other)
    other_recorder = TraceRecorder(journal, files, other.attempt_id, clock=clock)
    with pytest.raises(TraceError):
        other_recorder.emit("inspection", "started", artifact_ids=(record.artifact_id,))
    with pytest.raises(TraceError):
        other_recorder.read_artifact(record.artifact_id, max_bytes=100)
    path = files.root / record.internal_locator
    path.chmod(0o600)
    path.write_bytes(b"corrupt")
    with pytest.raises(TraceError):
        recorder.read_artifact(record.artifact_id, max_bytes=10)
    assert logs == []


def model_call(trace, *, with_response=True):
    recorder = trace[0]
    mapping = unit(trace)
    request = recorder.store_artifact(
        (b"PRIVATE_REQUEST",), kind="model_request", media_type="text/plain", max_bytes=100
    )
    response = (
        recorder.store_artifact(
            (b"PRIVATE_RESPONSE",), kind="model_response", media_type="text/plain", max_bytes=100
        )
        if with_response
        else None
    )
    return ModelCall(
        call_id=uuid4(),
        unit_id=mapping.unit_id,
        call_number=1,
        unit_input_sha256=mapping.input_sha256,
        model_sha256="d" * 64,
        prompt_sha256="e" * 64,
        schema_sha256="f" * 64,
        request_artifact_id=request.artifact_id,
        response_artifact_id=response.artifact_id if response else None,
        usage=Usage(input_tokens=None, output_tokens=None),
        duration=999.0,
        finish_reason="SECRET_FINISH",
        error=failure(trace, unit_id=mapping.unit_id),
        validation_error_kind="schema",
    )


@pytest.mark.parametrize(
    "usage", [Usage(input_tokens=None, output_tokens=None), Usage(input_tokens=0, output_tokens=0)]
)
def test_failed_call_preserves_ids_artifacts_nullable_usage_and_measured_duration(trace, usage):
    recorder, journal, _, clock, logs, attempt = trace
    call = model_call(trace).model_copy(update={"usage": usage})
    clock.value = 101.0
    started = recorder.mark()
    clock.value = 103.0
    saved = recorder.record_call(call, started_at=started, page_number=1)
    event_record = journal.events(attempt.attempt_id)[0]
    assert saved.call_id == event_record.call_id == call.call_id
    assert saved.usage == usage
    assert saved.duration == 2.0
    assert saved.finish_reason == "unknown"
    assert event_record.state == "failed"
    assert call.response_artifact_id == saved.response_artifact_id
    rendered = logs[0]
    assert json.loads(rendered)["usage"] == usage.model_dump()
    assert all(
        secret not in rendered
        for secret in ("PRIVATE_REQUEST", "PRIVATE_RESPONSE", "SECRET_FINISH", "SECRET_TOKEN")
    )


def test_failed_call_without_response_remains_inspectable(trace):
    recorder, journal, _, clock, logs, attempt = trace
    call = model_call(trace, with_response=False)
    clock.value = 102.0
    saved = recorder.record_call(call, started_at=101.0, page_number=1)
    assert saved.response_artifact_id is None
    assert saved.usage.input_tokens is None
    event = journal.events(attempt.attempt_id)[0]
    assert event.call_id == saved.call_id
    assert json.loads(logs[0])["artifact_ids"] == [str(call.request_artifact_id)]


@pytest.mark.parametrize(
    "field", ["model_sha256", "prompt_sha256", "schema_sha256", "unit_input_sha256"]
)
def test_call_identity_mismatch_never_records_call_or_event(trace, field):
    recorder, journal, _, _, logs, attempt = trace
    call = model_call(trace).model_copy(update={field: "9" * 64})
    with pytest.raises(TraceError, match="trace_identity_mismatch"):
        recorder.record_call(call, started_at=100.0, page_number=1)
    with journal.engine.connect() as connection:
        assert connection.exec_driver_sql("SELECT count(*) FROM model_calls").scalar_one() == 0
    assert journal.events(attempt.attempt_id) == ()
    assert logs == []


def test_page_must_belong_to_the_referenced_unit(trace):
    recorder, journal, _, _, logs, attempt = trace
    mapping = unit(trace)
    with journal.engine.connect() as connection:
        payload = connection.exec_driver_sql("SELECT record FROM page_observations").scalar_one()
    page = PageObservation.model_validate_json(payload)
    journal.save_page(page.model_copy(update={"observation_id": uuid4(), "page_number": 2}))
    with pytest.raises(TraceError, match="invalid_trace_scope"):
        recorder.emit("mapping", "started", page_number=2, unit_id=mapping.unit_id)
    assert journal.events(attempt.attempt_id) == ()
    assert logs == []


def test_failed_event_after_call_commit_preserves_the_call(trace, monkeypatch):
    recorder, journal, _, _, logs, attempt = trace
    call = model_call(trace)

    def broken(event):
        raise RuntimeError("SECRET_DATABASE")

    monkeypatch.setattr(journal, "append_event", broken)
    with pytest.raises(TraceError, match="trace_event_failed"):
        recorder.record_call(call, started_at=100.0, page_number=1)
    with journal.engine.connect() as connection:
        payload = connection.exec_driver_sql("SELECT record FROM model_calls").scalar_one()
    saved = ModelCall.model_validate_json(payload)
    assert saved.call_id == call.call_id
    assert "SECRET" not in saved.model_dump_json()
    assert journal.events(attempt.attempt_id) == ()
    assert logs == []


def test_invalid_scope_or_event_labels_do_not_persist_or_log(trace):
    recorder, journal, _, _, logs, attempt = trace
    for kwargs in (
        {"unit_id": uuid4()},
        {"page_number": 1},
        {"call_id": uuid4()},
        {"error": failure(trace).model_copy(update={"attempt_id": uuid4()})},
    ):
        with pytest.raises(TraceError):
            recorder.emit("model", "failed" if "error" in kwargs else "started", **kwargs)
    with pytest.raises(TraceError):
        recorder.emit("PRIVATE_DOCUMENT", "started")
    with pytest.raises(TraceError):
        recorder.emit("model", "failed")
    assert journal.events(attempt.attempt_id) == ()
    assert logs == []


def test_log_sink_failure_does_not_erase_the_persisted_event(trace):
    recorder, journal, _, clock, _, attempt = trace

    def broken(message):
        raise RuntimeError("SECRET_SINK")

    failing = TraceRecorder(journal, recorder.files, attempt.attempt_id, clock=clock, log=broken)
    with pytest.raises(TraceError, match="trace_sink_failed") as caught:
        failing.emit("inspection", "started")
    assert "SECRET_SINK" not in str(caught.value)
    assert len(journal.events(attempt.attempt_id)) == 1


def test_failed_event_write_emits_no_log(trace, monkeypatch):
    recorder, journal, _, _, logs, _ = trace

    def broken(record):
        raise RuntimeError("SECRET_DATABASE")

    monkeypatch.setattr(journal, "append_event", broken)
    with pytest.raises(TraceError):
        recorder.emit("inspection", "started")
    assert logs == []
