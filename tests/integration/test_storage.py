"""Disposable SQLite integration checks; synthetic records are not extraction evidence."""

import hashlib
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.exc import IntegrityError

from extraction_workbench.contracts import (
    Artifact,
    Attempt,
    CandidateEnvelope,
    Document,
    MappingUnit,
    ModelCall,
    PageObservation,
    SourceObject,
    StageEvent,
)
from extraction_workbench.storage import Journal, JournalError, journal_engine

ROOT = Path(__file__).resolve().parents[2]
NOW = datetime(2026, 10, 18, tzinfo=UTC)


def artifact(payload=b"synthetic source", kind="original", media_type="application/pdf"):
    identity = uuid4()
    return Artifact(
        artifact_id=identity,
        content_sha256=hashlib.sha256(payload).hexdigest(),
        byte_count=len(payload),
        kind=kind,
        media_type=media_type,
        internal_locator=f"objects/{identity.hex}/data",
    )


@pytest.fixture
def database(tmp_path):
    engine = journal_engine(tmp_path / "journal.sqlite")
    config = Config(str(ROOT / "alembic.ini"))
    with engine.begin() as connection:
        config.attributes["connection"] = connection
        command.upgrade(config, "head")
    journal = Journal(engine)
    blobs = {}

    def verify(record):
        return blobs[record.artifact_id]

    yield journal, engine, config, blobs, verify
    engine.dispose()


def document(database):
    journal, _, _, blobs, verify = database
    record = artifact()
    existing = journal.get_source(record.content_sha256)
    source = existing or SourceObject(
        content_sha256=record.content_sha256,
        byte_count=record.byte_count,
        detected_media_type="application/pdf",
        artifact_id=record.artifact_id,
        page_count=1,
    )
    if existing is not None:
        record = journal.get_artifact(existing.artifact_id)
    else:
        blobs[record.artifact_id] = b"synthetic source"
    doc = Document(
        document_id=uuid4(),
        source_sha256=source.content_sha256,
        original_filename="synthetic.pdf",
        created_at=NOW,
    )
    journal.add_document(source, doc, record, verify=verify)
    return source, doc


def attempt(doc, *, retry_of=None):
    return Attempt.model_validate_json(
        json.dumps(
            {
                "attempt_id": str(uuid4()),
                "document_id": str(doc.document_id),
                "retry_of_attempt_id": str(retry_of) if retry_of else None,
                "profile_id": "synthetic-rules",
                "configuration_sha256": "a" * 64,
                "version_manifest": {
                    "pipeline_id": "b" * 64,
                    "identities": [
                        {"component": "schema", "version": "extract-v1", "content_sha256": None}
                    ],
                },
                "state": "created",
                "started_at": None,
                "finished_at": None,
                "reason": None,
            }
        )
    )


def state(record, **updates):
    return type(record).model_validate({**record.model_dump(), **updates})


def running(database):
    source, doc = document(database)
    journal = database[0]
    created = attempt(doc)
    journal.create_attempt(created)
    active = state(created, state="running", started_at=NOW)
    journal.update_attempt(active)
    return source, doc, active


def complete(database, *, with_calls=False):
    journal, _, _, blobs, verify = database
    source, doc, active = running(database)
    observation_id, region_id, token_id, unit_id, candidate_id = [uuid4() for _ in range(5)]
    pending = PageObservation.model_validate_json(
        json.dumps(
            {
                "observation_id": str(observation_id),
                "attempt_id": str(active.attempt_id),
                "page_number": 1,
                "state": "pending",
                "method": None,
                "routing_signals": None,
                "geometry": None,
                "text": None,
                "regions": [],
                "tokens": [],
                "source_artifact_ids": [],
                "error": None,
            }
        )
    )
    journal.save_page(pending)
    journal.save_page(state(pending, state="observing"))
    observed_data = pending.model_dump(mode="json")
    observed_data.update(
        {
            "state": "observed",
            "method": "native",
            "text": "Invoice",
            "routing_signals": {
                "nonspace_characters": 7,
                "word_count": 1,
                "printable_ratio": 1.0,
                "invalid_boxes": 0,
                "reason": "synthetic",
            },
            "geometry": {
                "source_width": 100.0,
                "source_height": 100.0,
                "source_frame": "pdf_top_left_points",
                "crop_box": [0.0, 0.0, 100.0, 100.0],
                "rotation": 0,
                "bitmap_width": 100,
                "bitmap_height": 100,
                "render_dpi": 200,
                "source_to_canonical": {
                    "a": 0.01,
                    "b": 0.0,
                    "c": 0.0,
                    "d": 0.01,
                    "e": 0.0,
                    "f": 0.0,
                },
                "preprocessing_transforms": [],
                "orientation_normalized": False,
            },
            "regions": [
                {
                    "region_id": str(region_id),
                    "observation_id": str(observation_id),
                    "raw_polygon": [
                        {"x": 0.0, "y": 0.0},
                        {"x": 50.0, "y": 0.0},
                        {"x": 50.0, "y": 10.0},
                    ],
                    "canonical_bbox": {"x0": 0.0, "y0": 0.0, "x1": 0.5, "y1": 0.1},
                    "text": "Invoice",
                    "recognition_score": None,
                }
            ],
            "tokens": [
                {
                    "token_id": str(token_id),
                    "region_id": str(region_id),
                    "source_order": 0,
                    "text": "Invoice",
                    "raw_span": {"start": 0, "end": 7},
                }
            ],
            "source_artifact_ids": [str(source.artifact_id)],
        }
    )
    page = PageObservation.model_validate_json(json.dumps(observed_data))
    journal.save_page(page)
    unit = MappingUnit.model_validate_json(
        json.dumps(
            {
                "unit_id": str(unit_id),
                "attempt_id": str(active.attempt_id),
                "primary_page": 1,
                "page_numbers": [1],
                "kind": "header",
                "expected_roles": ["document_type"],
                "primary_region_ids": [str(region_id)],
                "primary_token_ids": [str(token_id)],
                "context_token_ids": [],
                "input_sha256": "c" * 64,
                "state": "pending",
                "error": None,
            }
        )
    )
    journal.save_unit(unit)
    journal.save_unit(state(unit, state="mapping"))
    calls = model_calls(database, active, unit) if with_calls else ()
    mapped = state(unit, state="mapped")
    journal.save_unit(mapped)
    missing = {
        "value": None,
        "status": "missing",
        "raw_text": None,
        "evidence": [],
        "normalization_rule": None,
    }
    candidate = {
        "schema_version": "extract-v1",
        "document_id": str(doc.document_id),
        "document_type": "invoice",
        "document_type_evidence": [
            {
                "document_sha256": source.content_sha256,
                "attempt_id": str(active.attempt_id),
                "observation_id": str(observation_id),
                "page_number": 1,
                "region_id": str(region_id),
                "token_ids": [str(token_id)],
                "raw_span": {"start": 0, "end": 7},
                "method": "native",
                "unit_id": None,
                "call_id": None,
            }
        ],
        "extraction_id": str(candidate_id),
        "pipeline_id": "b" * 64,
        "attempt_id": str(active.attempt_id),
        "vendor_name": missing,
        "document_number": missing,
        "document_date": missing,
        "currency": missing,
        "line_items": [],
        "printed_subtotal": missing,
        "printed_tax": missing,
        "printed_total": missing,
        "page_outcomes": [
            {
                "observation_id": str(observation_id),
                "attempt_id": str(active.attempt_id),
                "page_number": 1,
                "state": "observed",
                "method": "native",
                "error": None,
            }
        ],
        "findings": [],
        "processing_outcome": "complete",
        "proposal_only": True,
    }
    payload = json.dumps(candidate).encode()
    candidate_artifact = artifact(payload, "candidate", "application/json")
    blobs[candidate_artifact.artifact_id] = payload
    envelope = CandidateEnvelope.model_validate_json(
        json.dumps(
            {
                "source": source.model_dump(mode="json"),
                "document": doc.model_dump(mode="json"),
                "attempt": state(
                    active, state="succeeded", finished_at=NOW + timedelta(seconds=1)
                ).model_dump(mode="json"),
                "observations": [page.model_dump(mode="json")],
                "units": [mapped.model_dump(mode="json")],
                "model_calls": [call.model_dump(mode="json") for call in calls],
                "mode": "model" if with_calls else "rules",
                "currency_policy": {
                    "policy_sha256": "d" * 64,
                    "currencies": [{"code": "USD", "minor_units": 2}],
                },
                "candidate_record": {
                    "candidate_id": str(candidate_id),
                    "attempt_id": str(active.attempt_id),
                    "schema_version": "extract-v1",
                    "candidate_artifact_id": str(candidate_artifact.artifact_id),
                    "proposal_only": True,
                },
                "candidate": candidate,
            }
        )
    )
    return envelope, candidate_artifact


def model_calls(database, active, unit):
    journal, _, _, blobs, verify = database
    request = artifact(b"request", "model_request", "application/json")
    response = artifact(b"response", "model_response", "application/json")
    blobs[request.artifact_id], blobs[response.artifact_id] = b"request", b"response"
    for record in (request, response):
        journal.register_artifact(record, active.attempt_id, verify=verify)
    failure = {
        "code": "invalid_model_output",
        "message": "synthetic fault",
        "stage": "model",
        "document_id": str(active.document_id),
        "attempt_id": str(active.attempt_id),
        "page_number": 1,
        "unit_id": str(unit.unit_id),
        "limit_name": None,
        "configured_limit": None,
        "observed_value": None,
        "retryable": False,
    }
    first = ModelCall.model_validate_json(
        json.dumps(
            {
                "call_id": str(uuid4()),
                "unit_id": str(unit.unit_id),
                "call_number": 1,
                "unit_input_sha256": unit.input_sha256,
                "model_sha256": "e" * 64,
                "prompt_sha256": "f" * 64,
                "schema_sha256": "a" * 64,
                "request_artifact_id": str(request.artifact_id),
                "response_artifact_id": str(response.artifact_id),
                "usage": {"input_tokens": None, "output_tokens": None},
                "duration": 0.1,
                "finish_reason": "stop",
                "error": failure,
                "validation_error_kind": "syntax",
            }
        )
    )
    second = state(first, call_id=uuid4(), call_number=2, error=None, validation_error_kind=None)
    journal.record_call(first)
    journal.record_call(second)
    return first, second


def test_migration_and_foreign_keys_on_every_new_connection(database):
    journal, engine, _, _, _ = database
    expected = {
        "source_objects",
        "documents",
        "attempts",
        "page_observations",
        "mapping_units",
        "model_calls",
        "stage_events",
        "artifacts",
        "attempt_artifacts",
        "candidates",
    }
    assert set(inspect(engine).get_table_names()) == expected | {"alembic_version"}
    for _ in range(3):
        with engine.connect() as connection:
            assert connection.exec_driver_sql("PRAGMA foreign_keys").scalar_one() == 1
            assert connection.exec_driver_sql("PRAGMA recursive_triggers").scalar_one() == 1
            assert connection.exec_driver_sql("PRAGMA foreign_key_check").all() == []
    assert journal.history(uuid4()) == ()


def test_source_reuse_and_document_history_survive_reopen(database):
    journal, engine, _, blobs, verify = database
    source, doc, active = running(database)
    renamed = state(doc, document_id=uuid4(), original_filename="renamed.pdf")
    journal.add_document(source, renamed, journal.get_artifact(source.artifact_id), verify=verify)
    assert Journal(engine).get_source(source.content_sha256) == source
    assert Journal(engine).get_document(doc.document_id) == doc
    assert journal.history(doc.document_id) == (active,)
    assert journal.get_document(renamed.document_id).source_sha256 == source.content_sha256
    assert len(blobs) == 1


def test_bad_artifact_and_source_identity_roll_back_document_registration(database):
    journal, engine, _, blobs, verify = database
    record = artifact()
    blobs[record.artifact_id] = b"bad bytes"
    source = SourceObject(
        content_sha256=record.content_sha256,
        byte_count=record.byte_count,
        detected_media_type="application/pdf",
        artifact_id=record.artifact_id,
        page_count=1,
    )
    doc = Document(
        document_id=uuid4(),
        source_sha256=source.content_sha256,
        original_filename="source.pdf",
        created_at=NOW,
    )
    with pytest.raises(JournalError, match="artifact_verification_failed"):
        journal.add_document(source, doc, record, verify=verify)
    assert journal.get_artifact(record.artifact_id) is None
    blobs[record.artifact_id] = b"synthetic source"
    with pytest.raises(JournalError):
        journal.add_document(
            state(source, byte_count=source.byte_count + 1), doc, record, verify=verify
        )
    assert journal.get_document(doc.document_id) is None
    with engine.connect() as connection:
        assert connection.exec_driver_sql("SELECT count(*) FROM artifacts").scalar_one() == 0


def test_retry_must_reference_the_same_document(database):
    journal = database[0]
    _, doc, active = running(database)
    retry = attempt(doc, retry_of=active.attempt_id)
    journal.create_attempt(retry)
    assert journal.history(doc.document_id) == (active, retry)
    _, other = document(database)
    with pytest.raises(JournalError):
        journal.create_attempt(attempt(other, retry_of=active.attempt_id))


@pytest.mark.parametrize(
    "table",
    [
        "artifacts",
        "source_objects",
        "documents",
        "model_calls",
        "stage_events",
        "attempt_artifacts",
        "candidates",
    ],
)
def test_append_only_tables_reject_raw_update_and_delete(database, table):
    journal, engine, _, _, verify = database
    envelope, record = complete(database, with_calls=True)
    journal.append_event(
        StageEvent(
            event_id=uuid4(),
            sequence=0,
            attempt_id=envelope.attempt.attempt_id,
            page_number=1,
            unit_id=envelope.units[0].unit_id,
            call_id=envelope.model_calls[1].call_id,
            stage="mapping",
            state="complete",
            elapsed_seconds=0.1,
            error=None,
            details=(),
        )
    )
    journal.publish(envelope, record, verify=verify)
    for operation in ("UPDATE", "DELETE"):
        query = (
            f"UPDATE {table} SET record=record" if operation == "UPDATE" else f"DELETE FROM {table}"
        )
        if table == "attempt_artifacts" and operation == "UPDATE":
            query = "UPDATE attempt_artifacts SET artifact_id=artifact_id"
        with pytest.raises(IntegrityError), engine.begin() as connection:
            connection.exec_driver_sql(query)


def test_terminal_attempts_and_children_cannot_be_rewritten(database):
    journal, engine, _, _, verify = database
    envelope, record = complete(database)
    journal.publish(envelope, record, verify=verify)
    for sql in [
        "UPDATE attempts SET record=record",
        "DELETE FROM attempts",
        "UPDATE page_observations SET record=record",
        "DELETE FROM mapping_units",
        "UPDATE candidates SET record=record",
        "DELETE FROM artifacts",
    ]:
        with pytest.raises(IntegrityError), engine.begin() as connection:
            connection.exec_driver_sql(sql)
    assert journal.get_attempt(envelope.attempt.attempt_id).state == "succeeded"


def test_atomic_candidate_success_and_scoped_artifact_lookup(database):
    journal, engine, _, _, verify = database
    envelope, record = complete(database)
    active_connections = 0

    def checked_out(*args):
        nonlocal active_connections
        active_connections += 1

    def checked_in(*args):
        nonlocal active_connections
        active_connections -= 1

    event.listen(engine, "checkout", checked_out)
    event.listen(engine, "checkin", checked_in)

    def outside_transaction(artifact_record):
        assert active_connections == 0
        return verify(artifact_record)

    journal.publish(envelope, record, verify=outside_transaction)
    assert journal.get_attempt(envelope.attempt.attempt_id) == envelope.attempt
    assert journal.get_candidate(envelope.attempt.attempt_id) == envelope.candidate_record
    assert journal.artifact_for_attempt(envelope.attempt.attempt_id, record.artifact_id) == record
    assert journal.artifact_for_attempt(uuid4(), record.artifact_id) is None
    with engine.connect() as connection:
        assert connection.exec_driver_sql("PRAGMA foreign_key_check").all() == []


def test_success_without_candidate_and_candidate_without_success_cannot_commit(database):
    journal, engine, _, _, verify = database
    envelope, record = complete(database)
    identity = str(envelope.attempt.attempt_id)
    executed = False
    with pytest.raises(IntegrityError), engine.begin() as connection:
        connection.execute(
            text(
                "UPDATE attempts SET record=:record, candidate_id=:candidate "
                "WHERE attempt_id=:identity"
            ),
            {
                "record": json.dumps(
                    envelope.attempt.model_dump(mode="json"), sort_keys=True, separators=(",", ":")
                ),
                "candidate": str(envelope.candidate_record.candidate_id),
                "identity": identity,
            },
        )
        executed = True
    assert executed  # Deferred constraint fails at commit, after the UPDATE itself succeeds.
    journal.register_artifact(record, envelope.attempt.attempt_id, verify=verify)
    executed = False
    with pytest.raises(IntegrityError), engine.begin() as connection:
        connection.execute(
            text("INSERT INTO candidates(candidate_id,record) VALUES(:id,:record)"),
            {
                "id": str(envelope.candidate_record.candidate_id),
                "record": envelope.candidate_record.model_dump_json(),
            },
        )
        executed = True
    assert executed
    assert journal.get_candidate(envelope.attempt.attempt_id) is None
    assert journal.get_attempt(envelope.attempt.attempt_id).state == "running"


@pytest.mark.parametrize("failure", ["file", "manifest", "database", "saved-page"])
def test_failed_publication_exposes_neither_candidate_nor_success(database, failure):
    journal, engine, _, blobs, verify = database
    envelope, record = complete(database)
    if failure == "file":
        blobs[record.artifact_id] = b"corrupt"
    elif failure == "manifest":
        altered = envelope.candidate.model_dump(mode="json")
        altered["document_type"] = "quotation"
        payload = json.dumps(altered).encode()
        blobs[record.artifact_id] = payload
        record = state(
            record, content_sha256=hashlib.sha256(payload).hexdigest(), byte_count=len(payload)
        )
    elif failure == "database":
        with engine.begin() as connection:
            connection.exec_driver_sql(
                "CREATE TRIGGER inject_failure BEFORE INSERT ON candidates "
                "BEGIN SELECT RAISE(ABORT,'controlled failure'); END"
            )
    else:
        with engine.begin() as connection:
            connection.exec_driver_sql("DROP TRIGGER page_observations_transition")
            connection.exec_driver_sql(
                "UPDATE page_observations SET record=json_set(record,'$.text','wrong')"
            )
    with pytest.raises(JournalError):
        journal.publish(envelope, record, verify=verify)
    assert journal.get_attempt(envelope.attempt.attempt_id).state == "running"
    assert journal.get_candidate(envelope.attempt.attempt_id) is None
    assert journal.get_artifact(record.artifact_id) is None


def test_cross_attempt_artifact_and_candidate_links_fail(database):
    journal, engine, _, _, verify = database
    envelope, record = complete(database)
    _, doc, other = running(database)
    journal.register_artifact(record, other.attempt_id, verify=verify)
    with pytest.raises(JournalError):
        journal.publish(envelope, record, verify=verify)
    assert journal.get_candidate(envelope.attempt.attempt_id) is None
    assert journal.get_attempt(other.attempt_id).document_id == doc.document_id


def test_page_uniqueness_scope_and_state_graph_are_database_constraints(database):
    journal, engine, _, _, _ = database
    envelope, _ = complete(database)
    page = envelope.observations[0]
    duplicate = state(
        page,
        observation_id=uuid4(),
        state="pending",
        method=None,
        geometry=None,
        routing_signals=None,
        text=None,
        regions=(),
        tokens=(),
        source_artifact_ids=(),
    )
    with pytest.raises(JournalError):
        journal.save_page(duplicate)
    with pytest.raises(IntegrityError), engine.begin() as connection:
        connection.exec_driver_sql(
            "UPDATE attempts SET record=json_set(record,'$.state','created','$.started_at',NULL)"
        )
    with pytest.raises(JournalError):
        journal.update_attempt(envelope.attempt)


def test_foreign_keys_and_source_hash_size_agreement_reject_raw_sql(database):
    _, engine, _, _, _ = database
    source, _ = document(database)
    for payload in [
        {**source.model_dump(mode="json"), "content_sha256": "f" * 64},
        {
            **source.model_dump(mode="json"),
            "byte_count": source.byte_count + 1,
            "content_sha256": "e" * 64,
        },
    ]:
        with pytest.raises(IntegrityError), engine.begin() as connection:
            connection.execute(
                text("INSERT INTO source_objects(content_sha256,record) VALUES(:id,:record)"),
                {"id": payload["content_sha256"], "record": json.dumps(payload)},
            )


def test_empty_database_downgrade_roundtrip_and_nonempty_guard(database):
    journal, engine, config, _, _ = database
    with engine.begin() as connection:
        config.attributes["connection"] = connection
        command.downgrade(config, "base")
    assert set(inspect(engine).get_table_names()) == {"alembic_version"}
    with engine.begin() as connection:
        config.attributes["connection"] = connection
        command.upgrade(config, "head")
    document(database)
    with pytest.raises(RuntimeError, match="nonempty"), engine.begin() as connection:
        config.attributes["connection"] = connection
        command.downgrade(config, "base")
    assert journal.history(uuid4()) == ()


def test_model_call_uniqueness_and_eligible_repair_are_enforced(database):
    journal, engine, _, _, _ = database
    envelope, _ = complete(database, with_calls=True)
    unit = state(envelope.units[0], unit_id=uuid4(), state="pending")
    journal.save_unit(unit)
    journal.save_unit(state(unit, state="mapping"))
    first = state(envelope.model_calls[0], call_id=uuid4(), unit_id=unit.unit_id)
    journal.record_call(first)
    duplicate = state(first, call_id=uuid4())
    with pytest.raises(IntegrityError, match="UNIQUE"), engine.begin() as connection:
        connection.execute(
            text("INSERT INTO model_calls(call_id,attempt_id,record) VALUES(:id,:attempt,:record)"),
            {
                "id": str(duplicate.call_id),
                "attempt": str(envelope.attempt.attempt_id),
                "record": duplicate.model_dump_json(),
            },
        )
    second = state(first, call_id=uuid4(), call_number=2, error=None, validation_error_kind=None)
    journal.record_call(second)
    another = state(unit, unit_id=uuid4())
    journal.save_unit(another)
    journal.save_unit(state(another, state="mapping"))
    succeeded = state(second, call_id=uuid4(), call_number=1, unit_id=another.unit_id)
    journal.record_call(succeeded)
    with pytest.raises(JournalError):
        journal.record_call(state(succeeded, call_id=uuid4(), call_number=2))


def test_model_request_and_event_references_cannot_cross_attempts(database):
    journal, engine, _, blobs, verify = database
    envelope, _ = complete(database, with_calls=True)
    _, _, other = running(database)
    foreign = artifact(b"foreign", "model_request", "application/json")
    blobs[foreign.artifact_id] = b"foreign"
    journal.register_artifact(foreign, other.attempt_id, verify=verify)
    unit = state(envelope.units[0], unit_id=uuid4(), state="pending")
    journal.save_unit(unit)
    journal.save_unit(state(unit, state="mapping"))
    call = state(
        envelope.model_calls[1],
        call_id=uuid4(),
        call_number=1,
        unit_id=unit.unit_id,
        request_artifact_id=foreign.artifact_id,
    )
    with pytest.raises(JournalError):
        journal.record_call(call)
    event_record = StageEvent(
        event_id=uuid4(),
        sequence=0,
        attempt_id=other.attempt_id,
        page_number=None,
        unit_id=envelope.units[0].unit_id,
        call_id=envelope.model_calls[1].call_id,
        stage="model",
        state="failed",
        elapsed_seconds=0.1,
        error=None,
        details=(),
    )
    with pytest.raises(JournalError):
        journal.append_event(event_record)
    assert journal.events(other.attempt_id) == ()


def test_foreign_original_cannot_be_attached_to_an_attempt(database):
    journal, _, _, blobs, verify = database
    _, _, active = running(database)
    foreign = artifact(b"a different original")
    blobs[foreign.artifact_id] = b"a different original"
    source = SourceObject(
        content_sha256=foreign.content_sha256,
        byte_count=foreign.byte_count,
        detected_media_type="application/pdf",
        artifact_id=foreign.artifact_id,
        page_count=1,
    )
    doc = Document(
        document_id=uuid4(),
        source_sha256=source.content_sha256,
        original_filename="other.pdf",
        created_at=NOW,
    )
    journal.add_document(source, doc, foreign, verify=verify)
    with pytest.raises(JournalError):
        journal.register_artifact(foreign, active.attempt_id, verify=verify)


def test_event_order_duplicates_and_post_terminal_audit_are_preserved(database):
    journal, _, _, _, verify = database
    envelope, record = complete(database)
    journal.publish(envelope, record, verify=verify)
    first = StageEvent(
        event_id=uuid4(),
        sequence=0,
        attempt_id=envelope.attempt.attempt_id,
        page_number=None,
        unit_id=None,
        call_id=None,
        stage="inspection",
        state="observed",
        elapsed_seconds=0.0,
        error=None,
        details=(),
    )
    second = state(first, event_id=uuid4(), sequence=1)
    journal.append_event(first)
    journal.append_event(second)
    assert journal.events(envelope.attempt.attempt_id) == (first, second)
    with pytest.raises(JournalError):
        journal.append_event(state(first, event_id=uuid4()))
    assert journal.get_attempt(envelope.attempt.attempt_id) == envelope.attempt


def test_nonfinite_values_and_replace_cannot_bypass_constraints(database):
    journal, engine, _, _, _ = database
    envelope, _ = complete(database)
    record = StageEvent(
        event_id=uuid4(),
        sequence=0,
        attempt_id=envelope.attempt.attempt_id,
        page_number=None,
        unit_id=None,
        call_id=None,
        stage="fault",
        state="observed",
        elapsed_seconds=0.0,
        error=None,
        details=(),
    )
    payload = record.model_dump_json().replace('"elapsed_seconds":0.0', '"elapsed_seconds":1e999')
    with pytest.raises(IntegrityError), engine.begin() as connection:
        connection.execute(
            text("INSERT INTO stage_events(event_id,record) VALUES(:id,:record)"),
            {"id": str(record.event_id), "record": payload},
        )
    doc = state(envelope.document, original_filename="replacement.pdf")
    with pytest.raises(IntegrityError), engine.begin() as connection:
        connection.execute(
            text("INSERT OR REPLACE INTO documents(document_id,record) VALUES(:id,:record)"),
            {"id": str(doc.document_id), "record": doc.model_dump_json()},
        )
    assert journal.get_document(doc.document_id) == envelope.document


def test_invalid_records_fail_without_printing_private_inputs(database):
    journal = database[0]
    _, doc, active = running(database)
    invalid = active.model_copy(update={"profile_id": "", "configuration_sha256": "SECRET"})
    with pytest.raises(JournalError) as caught:
        journal.update_attempt(invalid)
    assert "SECRET" not in str(caught.value)
    assert journal.get_attempt(active.attempt_id) == active
    with pytest.raises(JournalError):
        journal.create_attempt(state(attempt(doc), state="running", started_at=NOW))


def test_journal_rejects_an_unconfigured_connection(database):
    _, doc = document(database)
    engine = create_engine("sqlite:///:memory:")
    try:
        with pytest.raises(JournalError, match="invalid_journal_record"):
            Journal(engine).create_attempt(attempt(doc))
    finally:
        engine.dispose()


def test_migration_requires_an_explicit_database_and_engine_creation_has_no_io(tmp_path):
    path = tmp_path / "not-created.sqlite"
    engine = journal_engine(path)
    assert not path.exists()
    engine.dispose()
    config = Config(str(ROOT / "alembic.ini"))
    with pytest.raises(RuntimeError, match="Explicit.*required"):
        command.upgrade(config, "head")
    assert not path.exists()
