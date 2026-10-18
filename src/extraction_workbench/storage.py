"""Strict SQLite journal services. Schema creation is an explicit Alembic operation.

File verification happens before write transactions. SQLite publishes candidate metadata and
the succeeded attempt together; this is not a filesystem/database distributed transaction.
Trusted callers authorize IDs and provide bounded artifact readers, never document instructions.
"""

import hashlib
import json
import sqlite3
from collections.abc import Callable, Iterable, Iterator, Sequence
from contextlib import contextmanager
from pathlib import Path
from typing import Literal
from uuid import UUID

from sqlalchemy import URL, Engine, create_engine, event, text
from sqlalchemy.engine import Connection
from sqlalchemy.pool import NullPool

from extraction_workbench.contracts import (
    Artifact,
    Attempt,
    Candidate,
    CandidateEnvelope,
    CandidateExtraction,
    Document,
    MappingUnit,
    ModelCall,
    PageObservation,
    SourceObject,
    StageEvent,
    StrictRecord,
)

ArtifactVerifier = Callable[[Artifact], bytes]
JournalErrorCode = Literal[
    "journal_write_failed",
    "journal_read_failed",
    "invalid_journal_record",
    "artifact_verification_failed",
    "candidate_publication_required",
]


class JournalError(ValueError):
    """Safe code without private records, database paths or SQL parameter diagnostics."""

    def __init__(self, code: JournalErrorCode) -> None:
        self.code = code
        super().__init__(code)


def journal_engine(path: Path) -> Engine:
    """Build a local engine without connecting, making directories or applying migrations."""
    if not isinstance(path, Path) or not path.is_absolute() or ".." in path.parts:
        raise JournalError("invalid_journal_record")
    engine = create_engine(
        URL.create("sqlite+pysqlite", database=str(path)),
        connect_args={"autocommit": False},
        poolclass=NullPool,
        hide_parameters=True,
    )

    @event.listens_for(engine, "connect")
    def configure(connection: sqlite3.Connection, entry: object) -> None:
        # Python 3.12 modern transaction mode also covers DDL. PRAGMAs must run outside BEGIN.
        previous = connection.autocommit
        connection.autocommit = True
        try:
            cursor = connection.cursor()
            try:
                cursor.execute("PRAGMA foreign_keys=ON")
                cursor.execute("PRAGMA recursive_triggers=ON")
                if cursor.execute("PRAGMA foreign_keys").fetchone() != (1,):
                    raise JournalError("journal_write_failed")
            finally:
                cursor.close()
        finally:
            connection.autocommit = previous

    return engine


def _json(record: StrictRecord) -> str:
    return json.dumps(
        record.model_dump(mode="json"),
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    )


def _validated[T: StrictRecord](record: T) -> T:
    try:
        return type(record).model_validate(record)
    except (ValueError, TypeError):
        raise JournalError("invalid_journal_record") from None


def _verify(record: Artifact, verify: ArtifactVerifier) -> bytes:
    try:
        payload = verify(record)
        if not isinstance(payload, bytes) or len(payload) != record.byte_count:
            raise JournalError("artifact_verification_failed")
        if hashlib.sha256(payload).hexdigest() != record.content_sha256:
            raise JournalError("artifact_verification_failed")
        return payload
    except Exception:
        raise JournalError("artifact_verification_failed") from None


def _insert(
    connection: Connection,
    table: str,
    key: str,
    identity: str,
    record: StrictRecord,
    *,
    reuse: bool = False,
) -> None:
    # Names are internal literals, never HTTP/operator/document strings.
    payload = _json(record)
    if reuse:
        existing = connection.execute(
            text(f"SELECT record FROM {table} WHERE {key}=:id"), {"id": identity}
        ).scalar_one_or_none()
        if existing is not None:
            if existing != payload:
                raise JournalError("invalid_journal_record")
            return
    connection.execute(
        text(f"INSERT INTO {table}({key},record) VALUES(:id,:record)"),
        {"id": identity, "record": payload},
    )


def _link(connection: Connection, attempt_id: UUID, artifact_id: UUID) -> None:
    connection.execute(
        text(
            "INSERT INTO attempt_artifacts(attempt_id,artifact_id) "
            "SELECT :attempt,:artifact WHERE NOT EXISTS(SELECT 1 FROM attempt_artifacts "
            "WHERE attempt_id=:attempt AND artifact_id=:artifact)"
        ),
        {"attempt": str(attempt_id), "artifact": str(artifact_id)},
    )


def _check_connection(connection: Connection) -> None:
    if connection.exec_driver_sql("PRAGMA foreign_keys").scalar_one() != 1 or (
        connection.exec_driver_sql("PRAGMA recursive_triggers").scalar_one() != 1
    ):
        raise JournalError("invalid_journal_record")


class Journal:
    """Short transactional persistence; no automatic migrations, retries, cleanup or recovery."""

    def __init__(self, engine: Engine) -> None:
        if engine.dialect.name != "sqlite":
            raise JournalError("invalid_journal_record")
        self.engine = engine

    @contextmanager
    def _transaction(self) -> Iterator[Connection]:
        try:
            with self.engine.begin() as connection:
                _check_connection(connection)
                yield connection
        except JournalError:
            raise
        except Exception:
            raise JournalError("journal_write_failed") from None

    def _get[T: StrictRecord](self, table: str, key: str, value: str, kind: type[T]) -> T | None:
        try:
            with self.engine.connect() as connection:
                _check_connection(connection)
                payload = connection.execute(
                    text(f"SELECT record FROM {table} WHERE {key}=:id"), {"id": value}
                ).scalar_one_or_none()
                return kind.model_validate_json(payload) if payload is not None else None
        except Exception:
            raise JournalError("journal_read_failed") from None

    def get_source(self, content_sha256: str) -> SourceObject | None:
        return self._get("source_objects", "content_sha256", content_sha256, SourceObject)

    def get_document(self, document_id: UUID) -> Document | None:
        return self._get("documents", "document_id", str(document_id), Document)

    def get_attempt(self, attempt_id: UUID) -> Attempt | None:
        return self._get("attempts", "attempt_id", str(attempt_id), Attempt)

    def get_artifact(self, artifact_id: UUID) -> Artifact | None:
        """Internal metadata lookup. Public services must use an authorized attempt scope."""
        return self._get("artifacts", "artifact_id", str(artifact_id), Artifact)

    def get_candidate(self, attempt_id: UUID) -> Candidate | None:
        return self._get("candidates", "attempt_id", str(attempt_id), Candidate)

    def history(self, document_id: UUID) -> tuple[Attempt, ...]:
        try:
            with self.engine.connect() as connection:
                _check_connection(connection)
                rows: Iterable[str] = connection.execute(
                    text("SELECT record FROM attempts WHERE document_id=:id ORDER BY rowid"),
                    {"id": str(document_id)},
                ).scalars()
                return tuple(Attempt.model_validate_json(row) for row in rows)
        except Exception:
            raise JournalError("journal_read_failed") from None

    def events(self, attempt_id: UUID) -> tuple[StageEvent, ...]:
        """Read append-only stored events; safe event construction belongs to T007."""
        try:
            with self.engine.connect() as connection:
                _check_connection(connection)
                rows: Iterable[str] = connection.execute(
                    text("SELECT record FROM stage_events WHERE attempt_id=:id ORDER BY sequence"),
                    {"id": str(attempt_id)},
                ).scalars()
                return tuple(StageEvent.model_validate_json(row) for row in rows)
        except Exception:
            raise JournalError("journal_read_failed") from None

    def artifact_for_attempt(self, attempt_id: UUID, artifact_id: UUID) -> Artifact | None:
        try:
            with self.engine.connect() as connection:
                _check_connection(connection)
                payload = connection.execute(
                    text(
                        "SELECT a.record FROM artifacts a JOIN attempt_artifacts aa "
                        "USING(artifact_id) WHERE aa.attempt_id=:attempt "
                        "AND a.artifact_id=:artifact"
                    ),
                    {"attempt": str(attempt_id), "artifact": str(artifact_id)},
                ).scalar_one_or_none()
                return Artifact.model_validate_json(payload) if payload is not None else None
        except Exception:
            raise JournalError("journal_read_failed") from None

    def add_document(
        self,
        source: SourceObject,
        document: Document,
        artifact: Artifact,
        *,
        verify: ArtifactVerifier,
    ) -> None:
        source, document, artifact = _validated(source), _validated(document), _validated(artifact)
        if document.source_sha256 != source.content_sha256 or (
            source.artifact_id,
            source.content_sha256,
            source.byte_count,
            source.detected_media_type,
        ) != (
            artifact.artifact_id,
            artifact.content_sha256,
            artifact.byte_count,
            artifact.media_type,
        ):
            raise JournalError("invalid_journal_record")
        _verify(artifact, verify)
        with self._transaction() as connection:
            _insert(
                connection,
                "artifacts",
                "artifact_id",
                str(artifact.artifact_id),
                artifact,
                reuse=True,
            )
            _insert(
                connection,
                "source_objects",
                "content_sha256",
                source.content_sha256,
                source,
                reuse=True,
            )
            _insert(connection, "documents", "document_id", str(document.document_id), document)

    def create_attempt(self, attempt: Attempt) -> None:
        attempt = _validated(attempt)
        if attempt.state != "created":
            raise JournalError("invalid_journal_record")
        with self._transaction() as connection:
            _insert(connection, "attempts", "attempt_id", str(attempt.attempt_id), attempt)
            original: str = connection.execute(
                text(
                    "SELECT s.artifact_id FROM source_objects s JOIN documents d "
                    "ON d.source_sha256=s.content_sha256 WHERE d.document_id=:id"
                ),
                {"id": str(attempt.document_id)},
            ).scalar_one()
            _link(connection, attempt.attempt_id, UUID(original))

    def update_attempt(self, attempt: Attempt) -> None:
        attempt = _validated(attempt)
        if attempt.state == "succeeded":
            raise JournalError("candidate_publication_required")
        with self._transaction() as connection:
            result = connection.execute(
                text("UPDATE attempts SET record=:record WHERE attempt_id=:id"),
                {"record": _json(attempt), "id": str(attempt.attempt_id)},
            )
            if result.rowcount != 1:
                raise JournalError("invalid_journal_record")

    def register_artifact(
        self, artifact: Artifact, attempt_id: UUID, *, verify: ArtifactVerifier
    ) -> None:
        artifact = _validated(artifact)
        _verify(artifact, verify)
        with self._transaction() as connection:
            _insert(
                connection,
                "artifacts",
                "artifact_id",
                str(artifact.artifact_id),
                artifact,
                reuse=True,
            )
            _link(connection, attempt_id, artifact.artifact_id)

    def _save_child(self, table: str, key: str, identity: UUID, record: StrictRecord) -> None:
        with self._transaction() as connection:
            exists = connection.execute(
                text(f"SELECT 1 FROM {table} WHERE {key}=:id"), {"id": str(identity)}
            ).scalar_one_or_none()
            if exists is None:
                _insert(connection, table, key, str(identity), record)
            else:
                connection.execute(
                    text(f"UPDATE {table} SET record=:record WHERE {key}=:id"),
                    {"record": _json(record), "id": str(identity)},
                )

    def save_page(self, page: PageObservation) -> None:
        page = _validated(page)
        self._save_child("page_observations", "observation_id", page.observation_id, page)

    def save_unit(self, unit: MappingUnit) -> None:
        unit = _validated(unit)
        self._save_child("mapping_units", "unit_id", unit.unit_id, unit)

    def record_call(self, call: ModelCall) -> None:
        call = _validated(call)
        with self._transaction() as connection:
            attempt: str = connection.execute(
                text("SELECT attempt_id FROM mapping_units WHERE unit_id=:id"),
                {"id": str(call.unit_id)},
            ).scalar_one()
            connection.execute(
                text(
                    "INSERT INTO model_calls(call_id,attempt_id,record) "
                    "VALUES(:id,:attempt,:record)"
                ),
                {"id": str(call.call_id), "attempt": attempt, "record": _json(call)},
            )

    def append_event(self, event_record: StageEvent) -> None:
        event_record = _validated(event_record)
        with self._transaction() as connection:
            _insert(
                connection, "stage_events", "event_id", str(event_record.event_id), event_record
            )

    def publish(
        self, envelope: CandidateEnvelope, artifact: Artifact, *, verify: ArtifactVerifier
    ) -> None:
        """Validate files/contracts first, then publish success/reference together or neither."""
        envelope, artifact = _validated(envelope), _validated(artifact)
        manifest = envelope.candidate_record
        if manifest.candidate_artifact_id != artifact.artifact_id:
            raise JournalError("invalid_journal_record")
        payload = _verify(artifact, verify)
        try:
            candidate = CandidateExtraction.model_validate_json(payload)
        except ValueError:
            raise JournalError("invalid_journal_record") from None
        if candidate != envelope.candidate:
            raise JournalError("invalid_journal_record")
        references = {envelope.source.artifact_id}
        for page in envelope.observations:
            references.update(page.source_artifact_ids)
        for call in envelope.model_calls:
            references.add(call.request_artifact_id)
            if call.response_artifact_id is not None:
                references.add(call.response_artifact_id)
        for identity in references:
            reference = self.artifact_for_attempt(envelope.attempt.attempt_id, identity)
            if reference is None:
                raise JournalError("invalid_journal_record")
            _verify(reference, verify)
        with self._transaction() as connection:
            for table_name, key, record_identity, expected in (
                (
                    "source_objects",
                    "content_sha256",
                    envelope.source.content_sha256,
                    envelope.source,
                ),
                ("documents", "document_id", str(envelope.document.document_id), envelope.document),
            ):
                saved: str = connection.execute(
                    text(f"SELECT record FROM {table_name} WHERE {key}=:id"),
                    {"id": record_identity},
                ).scalar_one()
                if saved != _json(expected):
                    raise JournalError("invalid_journal_record")
            for table_name, expected_rows in (
                ("page_observations", envelope.observations),
                ("mapping_units", envelope.units),
                ("model_calls", envelope.model_calls),
            ):
                saved_rows: Sequence[str] = (
                    connection.execute(
                        text(f"SELECT record FROM {table_name} WHERE attempt_id=:id"),
                        {"id": str(envelope.attempt.attempt_id)},
                    )
                    .scalars()
                    .all()
                )
                if sorted(saved_rows) != sorted(_json(row) for row in expected_rows):
                    raise JournalError("invalid_journal_record")
            _insert(
                connection,
                "artifacts",
                "artifact_id",
                str(artifact.artifact_id),
                artifact,
                reuse=True,
            )
            _link(connection, envelope.attempt.attempt_id, artifact.artifact_id)
            _insert(connection, "candidates", "candidate_id", str(manifest.candidate_id), manifest)
            result = connection.execute(
                text(
                    "UPDATE attempts SET record=:record,candidate_id=:candidate "
                    "WHERE attempt_id=:id"
                ),
                {
                    "record": _json(envelope.attempt),
                    "candidate": str(manifest.candidate_id),
                    "id": str(envelope.attempt.attempt_id),
                },
            )
            if result.rowcount != 1:
                raise JournalError("invalid_journal_record")
