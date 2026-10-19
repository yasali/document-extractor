"""Real disposable artifacts/SQLite and synthetic uploads; no runtime DB or extraction."""

import hashlib
import io
import json
from dataclasses import FrozenInstanceError
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from PIL import Image
from pydantic import ValidationError
from reportlab.lib.pdfencrypt import StandardEncryption
from reportlab.pdfgen.canvas import Canvas
from sqlalchemy import text

from extraction_workbench.artifacts import ArtifactError, ArtifactStore
from extraction_workbench.config import load_profile
from extraction_workbench.contracts import Attempt, Document, SourceObject
from extraction_workbench.ingestion import Ingester, IngestionError
from extraction_workbench.storage import Journal, journal_engine

ROOT = Path(__file__).resolve().parents[2]


def pdf(*, pages=1, label="Synthetic invoice", password=None):
    buffer = io.BytesIO()
    cipher = StandardEncryption(password, ownerPassword="owner") if password is not None else None
    canvas = Canvas(buffer, pagesize=(200, 150), invariant=1, encrypt=cipher)
    for _ in range(pages):
        canvas.drawString(20, 80, label)
        canvas.showPage()
    canvas.save()
    return buffer.getvalue()


def image(fmt="PNG", *, size=(80, 60), color="white"):
    buffer = io.BytesIO()
    Image.new("RGB", size, color).save(buffer, format=fmt)
    return buffer.getvalue()


def limits(**changes):
    base = load_profile(ROOT / "configs/extract-rules.toml").limits
    return type(base).model_validate(base.model_dump() | changes)


@pytest.fixture
def world(tmp_path):
    engine = journal_engine(tmp_path / "test.sqlite")
    config = Config(str(ROOT / "alembic.ini"))
    with engine.begin() as connection:
        config.attributes["connection"] = connection
        command.upgrade(config, "head")
    with ArtifactStore(tmp_path / "artifacts", create=True) as store:
        yield store, Journal(engine), tmp_path
    engine.dispose()


def service(world, **changes):
    return Ingester(world[0], world[1], limits(**changes))


def counts(world):
    with world[1].engine.connect() as connection:
        return {
            name: connection.execute(text(f"SELECT count(*) FROM {name}")).scalar_one()
            for name in ("artifacts", "source_objects", "documents", "attempts")
        }


@pytest.mark.parametrize(
    "data,media",
    [(pdf(), "application/pdf"), (image(), "image/png"), (image("JPEG"), "image/jpeg")],
)
def test_received_original_is_exact_verified_and_has_no_processing_attempt(world, data, media):
    result = service(world).ingest((data[:7], b"", data[7:]), original_filename="wrong.extension")
    store, journal, _ = world
    assert result.state == "received" and not result.source_reused
    assert result.source.content_sha256 == hashlib.sha256(data).hexdigest()
    assert result.source.byte_count == len(data) and result.source.detected_media_type == media
    assert result.document.source_sha256 == result.source.content_sha256
    assert result.document.original_filename == "wrong.extension"
    assert result.document.created_at.utcoffset().total_seconds() == 0
    assert journal.get_document(result.document.document_id) == result.document
    assert (
        store.read_bytes(
            result.source.artifact_id,
            lookup=journal.get_artifact,
            max_bytes=limits().max_upload_bytes,
        )
        == data
    )
    assert counts(world) == dict(artifacts=1, source_objects=1, documents=1, attempts=0)
    assert journal.history(result.document.document_id) == ()


def test_repeat_upload_shares_source_but_keeps_document_ids_names_and_history(world):
    ingest = service(world)
    data = pdf()
    first = ingest.ingest((data,), original_filename="first.pdf")
    active = Attempt.model_validate_json(
        json.dumps(
            dict(
                attempt_id=str(uuid4()),
                document_id=str(first.document.document_id),
                retry_of_attempt_id=None,
                profile_id="synthetic-rules",
                configuration_sha256="c" * 64,
                version_manifest=dict(
                    pipeline_id="d" * 64,
                    identities=[
                        dict(component="schema", version="extract-v1", content_sha256=None)
                    ],
                ),
                state="created",
                started_at=None,
                finished_at=None,
                reason=None,
            )
        )
    )
    world[1].create_attempt(active)
    second = ingest.ingest((data,), original_filename="renamed.png")
    third = ingest.ingest((data,), original_filename="first.pdf")
    assert second.source == third.source == first.source
    assert second.source_reused and third.source_reused
    assert len({r.document.document_id for r in (first, second, third)}) == 3
    assert world[1].get_document(first.document.document_id) == first.document
    assert world[1].history(first.document.document_id) == (active,)
    assert world[1].history(second.document.document_id) == ()
    assert counts(world) == dict(artifacts=1, source_objects=1, documents=3, attempts=1)
    (world[2] / "repeat-upload.json").write_text(
        json.dumps([r.model_dump(mode="json") for r in (first, second, third)], indent=2) + "\n"
    )


def test_same_filename_different_bytes_does_not_overwrite_original(world):
    ingest = service(world)
    a = ingest.ingest((image(color="white"),), original_filename="same.png")
    b = ingest.ingest((image(color="red"),), original_filename="same.png")
    assert a.source.content_sha256 != b.source.content_sha256
    assert a.source.artifact_id != b.source.artifact_id
    assert world[1].get_document(a.document.document_id) == a.document
    assert counts(world) == dict(artifacts=2, source_objects=2, documents=2, attempts=0)


@pytest.mark.parametrize(
    "name",
    [
        "../../outside.pdf",
        "/tmp/absolute.png",
        "<script>alert(1)</script>.pdf",
        "$(touch nope).pdf",
    ],
)
def test_filename_remains_literal_metadata_and_never_selects_a_path(world, name):
    result = service(world).ingest((pdf(),), original_filename=name)
    assert result.document.original_filename == name
    artifact = world[1].get_artifact(result.source.artifact_id)
    assert artifact.internal_locator == f"objects/{artifact.artifact_id.hex}/data"
    assert world[1].get_document(result.document.document_id).original_filename == name


@pytest.mark.parametrize("claim", [None, 0, 1, 10**9])
def test_actual_bytes_are_authoritative_over_length_hints_at_the_inclusive_limit(world, claim):
    data = pdf()
    result = service(world, max_upload_bytes=len(data)).ingest(
        (data,), original_filename="input.pdf", claimed_byte_count=claim
    )
    assert result.source.byte_count == len(data)


def test_limit_plus_one_stops_before_inspection_storage_or_draining_more_chunks(world):
    data = pdf()
    reached = []

    def stream():
        yield data
        yield b"x"
        reached.append("drained")
        raise AssertionError("Must stop after exceeding the bound")

    with pytest.raises(IngestionError) as caught:
        service(world, max_upload_bytes=len(data)).ingest(
            stream(), original_filename="oversize.pdf", claimed_byte_count=0
        )
    assert caught.value.code == "upload_too_large"
    assert (
        caught.value.configured_limit == len(data) and caught.value.observed_value == len(data) + 1
    )
    assert not reached and all(value == 0 for value in counts(world).values())
    assert not list(world[0].root.glob("objects/*/data"))


@pytest.mark.parametrize("chunk", ["text", bytearray(b"bytes"), memoryview(b"bytes"), None, 1])
def test_invalid_stream_chunks_fail_without_persisting_an_accepted_upload(world, chunk):
    with pytest.raises(IngestionError, match="invalid_upload_stream"):
        service(world).ingest((b"%PDF-", chunk), original_filename="invalid.pdf")
    assert counts(world)["documents"] == 0 and counts(world)["artifacts"] == 0


def test_interrupted_generator_has_safe_error_and_no_accepted_source(world):
    def interrupted():
        yield b"%PDF-1.7\n"
        raise RuntimeError("PRIVATE source/secret failure detail")

    with pytest.raises(IngestionError) as caught:
        service(world).ingest(interrupted(), original_filename="private.pdf")
    assert str(caught.value) == "upload_read_failed"
    assert all(value == 0 for value in counts(world).values())


@pytest.mark.parametrize(
    "data,code",
    [
        (b"", "empty_upload"),
        (b"not supported", "unsupported_media"),
        (b"%PDF-1.7\ninvalid", "corrupt_document"),
        (pdf(password="secret"), "encrypted_document"),
    ],
)
def test_rejected_container_creates_no_accepted_records_or_published_original(world, data, code):
    with pytest.raises(IngestionError, match=code):
        service(world).ingest((data,), original_filename="input.pdf")
    assert all(value == 0 for value in counts(world).values())
    assert not list(world[0].root.glob("objects/*/data"))


def test_page_and_pixel_rejection_keeps_earlier_uploads_unchanged(world):
    first = service(world).ingest((pdf(),), original_filename="first.pdf")
    with pytest.raises(IngestionError, match="page_limit_exceeded"):
        service(world, max_pages=1).ingest((pdf(pages=2),), original_filename="too-many.pdf")
    with pytest.raises(IngestionError, match="pixel_limit_exceeded"):
        service(world, max_page_pixels=100).ingest((image(),), original_filename="too-large.png")
    assert world[1].get_document(first.document.document_id) == first.document
    assert counts(world) == dict(artifacts=1, source_objects=1, documents=1, attempts=0)


@pytest.mark.parametrize("name", ["", "  ", None, 123])
def test_bad_filename_is_rejected_before_stream_consumption(world, name):
    read = []

    def stream():
        read.append(True)
        yield pdf()

    with pytest.raises(IngestionError, match="invalid_upload_metadata"):
        service(world).ingest(stream(), original_filename=name)
    assert not read and counts(world)["documents"] == 0


@pytest.mark.parametrize("claim", [-1, True, 1.5, "100"])
def test_invalid_length_hint_cannot_be_coerced_into_metadata(world, claim):
    with pytest.raises(IngestionError, match="invalid_upload_metadata"):
        service(world).ingest((pdf(),), original_filename="input.pdf", claimed_byte_count=claim)
    assert counts(world)["documents"] == 0


def test_configuration_is_frozen_and_revalidated(world):
    ingest = service(world)
    with pytest.raises(FrozenInstanceError):
        ingest.limits = limits(max_upload_bytes=1)
    with pytest.raises(ValidationError):
        Ingester(world[0], world[1], limits().model_copy(update={"max_upload_bytes": 0}))


def test_corrupt_or_missing_reused_original_is_never_repaired_silently(world):
    first = service(world).ingest((pdf(),), original_filename="first.pdf")
    record = world[1].get_artifact(first.source.artifact_id)
    path = world[0].root / record.internal_locator
    path.chmod(0o600)
    path.write_bytes(b"x" * record.byte_count)
    with pytest.raises(IngestionError, match="artifact_hash_mismatch"):
        service(world).ingest((pdf(),), original_filename="again.pdf")
    path.unlink()  # Explicit corruption fixture in this disposable test only.
    with pytest.raises(IngestionError):
        service(world).ingest((pdf(),), original_filename="again.pdf")
    assert counts(world) == dict(artifacts=1, source_objects=1, documents=1, attempts=0)


def test_conflicting_source_metadata_rejects_reuse(world, monkeypatch):
    first = service(world).ingest((pdf(),), original_filename="first.pdf")
    conflict = SourceObject.model_validate(first.source.model_dump() | {"page_count": 2})
    monkeypatch.setattr(world[1], "get_source", lambda digest: conflict)
    with pytest.raises(IngestionError, match="source_metadata_conflict"):
        service(world).ingest((pdf(),), original_filename="again.pdf")
    assert counts(world)["documents"] == 1


def test_artifact_write_failure_does_not_publish_a_source_or_document(world, monkeypatch):
    def fail(*a, **k):
        raise ArtifactError("artifact_write_failed")

    monkeypatch.setattr(world[0], "put", fail)
    with pytest.raises(IngestionError, match="artifact_write_failed"):
        service(world).ingest((pdf(),), original_filename="fail.pdf")
    assert all(value == 0 for value in counts(world).values())


def test_journal_failure_rolls_back_metadata_and_retains_the_complete_file(world):
    store, journal, _ = world
    with journal.engine.begin() as connection:
        connection.exec_driver_sql(
            "CREATE TRIGGER controlled_failure BEFORE INSERT ON documents "
            "BEGIN SELECT RAISE(ABORT,'PRIVATE failure'); END"
        )
    with pytest.raises(IngestionError) as caught:
        service(world).ingest((pdf(),), original_filename="fail.pdf")
    assert str(caught.value) == "journal_write_failed"
    assert caught.value.artifact_id is not None and caught.value.document_id is not None
    assert all(value == 0 for value in counts(world).values())
    orphans = list(store.root.glob("objects/*/data"))
    assert len(orphans) == 1 and orphans[0].read_bytes() == pdf()


def test_conflicting_source_insert_race_fails_safely_without_overwriting_the_winner(
    world, monkeypatch
):
    store, journal, _ = world
    actual_add = journal.add_document
    winner = {}

    def racing_add(source, document, artifact, *, verify):
        if not winner:
            other = store.put(
                (pdf(),),
                kind="original",
                media_type="application/pdf",
                max_bytes=limits().max_upload_bytes,
            )
            other_source = SourceObject.model_validate(
                source.model_dump() | {"artifact_id": other.artifact_id}
            )
            other_doc = Document(
                document_id=uuid4(),
                source_sha256=source.content_sha256,
                original_filename="winner.pdf",
                created_at=datetime.now(UTC),
            )
            actual_add(
                other_source,
                other_doc,
                other,
                verify=lambda record: store.read_bytes(
                    record.artifact_id,
                    lookup=lambda key: other if key == other.artifact_id else None,
                    max_bytes=limits().max_upload_bytes,
                ),
            )
            winner["document"] = other_doc
        actual_add(source, document, artifact, verify=verify)

    monkeypatch.setattr(journal, "add_document", racing_add)
    # The existing journal explicitly rejects different metadata under an existing key.
    with pytest.raises(IngestionError, match="invalid_journal_record") as caught:
        service(world).ingest((pdf(),), original_filename="loser.pdf")
    assert journal.get_document(caught.value.document_id) is None
    assert (
        journal.get_source(hashlib.sha256(pdf()).hexdigest()).artifact_id
        != caught.value.artifact_id
    )
    assert counts(world) == dict(artifacts=1, source_objects=1, documents=1, attempts=0)
    assert journal.get_document(winner["document"].document_id) == winner["document"]
    assert len(list(store.root.glob("objects/*/data"))) == 2


def test_missing_reused_artifact_metadata_does_not_adopt_a_new_file(world, monkeypatch):
    first = service(world).ingest((pdf(),), original_filename="first.pdf")
    monkeypatch.setattr(world[1], "get_artifact", lambda key: None)
    with pytest.raises(IngestionError, match="source_artifact_missing"):
        service(world).ingest((pdf(),), original_filename="again.pdf")
    assert world[1].get_document(first.document.document_id) == first.document
    assert counts(world)["documents"] == 1
    assert len(list(world[0].root.glob("objects/*/data"))) == 1


def test_conflicting_artifact_metadata_blocks_reuse_before_reading_it(world, monkeypatch):
    first = service(world).ingest((pdf(),), original_filename="first.pdf")
    artifact = world[1].get_artifact(first.source.artifact_id)
    conflicting = type(artifact).model_validate(artifact.model_dump() | {"media_type": "image/png"})
    monkeypatch.setattr(world[1], "get_artifact", lambda key: conflicting)
    with pytest.raises(IngestionError, match="source_metadata_conflict"):
        service(world).ingest((pdf(),), original_filename="again.pdf")
    assert counts(world)["documents"] == 1


def test_source_is_verified_again_immediately_before_journal_publication(world, monkeypatch):
    first = service(world).ingest((pdf(),), original_filename="first.pdf")
    record = world[1].get_artifact(first.source.artifact_id)
    path = world[0].root / record.internal_locator
    actual_add = world[1].add_document

    def tamper(*args, **kwargs):
        path.chmod(0o600)
        path.write_bytes(b"x" * record.byte_count)
        actual_add(*args, **kwargs)

    monkeypatch.setattr(world[1], "add_document", tamper)
    with pytest.raises(IngestionError, match="artifact_verification_failed"):
        service(world).ingest((pdf(),), original_filename="again.pdf")
    assert counts(world) == dict(artifacts=1, source_objects=1, documents=1, attempts=0)
    assert world[1].get_document(first.document.document_id) == first.document


def test_short_staging_write_is_not_treated_as_an_accepted_upload(world, monkeypatch):
    from contextlib import contextmanager

    import extraction_workbench.ingestion as module

    @contextmanager
    def short_file(*args, **kwargs):
        class ShortFile:
            def write(self, data):
                return len(data) - 1

        yield ShortFile()

    monkeypatch.setattr(module, "TemporaryFile", short_file)
    with pytest.raises(IngestionError, match="upload_staging_failed"):
        service(world).ingest((pdf(),), original_filename="short.pdf")
    assert all(value == 0 for value in counts(world).values())
