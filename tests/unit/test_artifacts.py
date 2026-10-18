"""Real temporary filesystem faults; no database/publication or provider-quality claims."""

import errno
import hashlib
import os
import subprocess
import sys
from uuid import UUID, uuid4

import pytest

from extraction_workbench import artifacts
from extraction_workbench.artifacts import ArtifactError, ArtifactStore
from extraction_workbench.contracts import Artifact, SourceObject


@pytest.fixture
def store(tmp_path):
    with ArtifactStore(tmp_path / "store", create=True) as value:
        yield value


def put(store, chunks=(b"original bytes",), **kwargs):
    return store.put(chunks, kind="original", media_type="application/pdf", max_bytes=100, **kwargs)


def read(store, record, max_bytes=100):
    return store.read_bytes(record.artifact_id, lookup=lambda identity: record, max_bytes=max_bytes)


def changed(record, **updates):
    return Artifact.model_validate({**record.model_dump(), **updates})


def test_complete_hashed_bytes_round_trip_and_source_metadata(store):
    payload = b"synthetic source bytes"
    record = put(
        store,
        (payload[:8], b"", payload[8:]),
        expected_byte_count=len(payload),
        expected_sha256=hashlib.sha256(payload).hexdigest(),
    )
    assert read(store, record) == payload
    assert record.byte_count == len(payload)
    assert record.content_sha256 == hashlib.sha256(payload).hexdigest()
    assert record.internal_locator == f"objects/{record.artifact_id.hex}/data"
    assert not list((store.root / "pending").iterdir())
    assert (store.root / record.internal_locator).stat().st_mode & 0o777 == 0o400
    source = SourceObject(
        content_sha256=record.content_sha256,
        byte_count=record.byte_count,
        detected_media_type="application/pdf",
        artifact_id=record.artifact_id,
        page_count=1,
    )
    assert source.artifact_id == record.artifact_id


def test_original_identity_survives_filename_change_and_store_reopen(store, tmp_path):
    path = tmp_path / "first.pdf"
    path.write_bytes(b"same original")
    first = put(store, (path.read_bytes(),))
    renamed = path.rename(tmp_path / "renamed.pdf")
    second = put(store, (renamed.read_bytes(),))
    assert first.artifact_id != second.artifact_id
    assert first.content_sha256 == second.content_sha256
    with ArtifactStore(store.root) as reopened:
        assert read(reopened, first) == read(reopened, second) == b"same original"


def test_exact_bound_and_empty_generic_artifact_are_supported(store):
    assert put(store, (b"a" * 100,)).byte_count == 100
    empty = put(store, ())
    assert empty.byte_count == 0
    assert empty.content_sha256 == hashlib.sha256(b"").hexdigest()
    assert read(store, empty) == b""


def test_actual_byte_overrun_fails_without_trimming_or_publication(store):
    with pytest.raises(ArtifactError, match="artifact_limit_exceeded"):
        put(store, (b"a" * 99, b"XX"))
    assert not list((store.root / "objects").iterdir())
    pending = list((store.root / "pending").glob("*/data"))
    assert len(pending) == 1
    assert pending[0].read_bytes() == b"a" * 99


@pytest.mark.parametrize(
    "kwargs,code",
    [
        ({"expected_byte_count": 2}, "artifact_size_mismatch"),
        ({"expected_sha256": "0" * 64}, "artifact_hash_mismatch"),
    ],
)
def test_expected_content_mismatch_never_publishes(store, kwargs, code):
    with pytest.raises(ArtifactError, match=code):
        put(store, **kwargs)
    assert not list((store.root / "objects").iterdir())
    assert len(list((store.root / "pending").iterdir())) == 1


@pytest.mark.parametrize("maximum", [True, 0, -1, 1.5, float("inf"), "100"])
def test_invalid_maximum_starts_no_artifact_write(store, maximum):
    with pytest.raises(ArtifactError, match="invalid_artifact_metadata"):
        store.put((b"a",), kind="original", media_type="application/pdf", max_bytes=maximum)
    assert not list(store.root.iterdir())


@pytest.mark.parametrize(
    "kwargs",
    [
        {"expected_byte_count": True},
        {"expected_byte_count": -1},
        {"expected_byte_count": 101},
        {"expected_sha256": "invalid-secret"},
    ],
)
def test_invalid_expectations_start_no_write(store, kwargs):
    with pytest.raises(ArtifactError, match="invalid_artifact_metadata"):
        put(store, **kwargs)
    assert not list(store.root.iterdir())


@pytest.mark.parametrize("chunk", ["secret source", bytearray(b"x"), None, 3])
def test_nonbytes_input_is_rejected_without_private_content_in_error(store, chunk):
    with pytest.raises(ArtifactError) as caught:
        put(store, (chunk,))
    assert "secret source" not in str(caught.value)
    assert not list((store.root / "objects").iterdir())


@pytest.mark.parametrize(
    "locator",
    [
        "../outside",
        "/private/secret",
        "objects/../outside",
        "pending/anything/data",
        "objects/not-a-uuid/data",
        "objects/00000000000000000000000000000000/data",
    ],
)
def test_lookup_rejects_path_escape_and_foreign_locator(store, locator):
    record = changed(put(store), internal_locator=locator)
    with pytest.raises(ArtifactError, match="invalid_artifact_locator"):
        read(store, record)


def test_lookup_is_id_only_and_checks_returned_record_identity(store):
    record = put(store)
    with pytest.raises(ArtifactError, match="artifact_not_found"):
        store.read_bytes(uuid4(), lookup=lambda identity: None, max_bytes=100)
    with pytest.raises(ArtifactError, match="invalid_artifact_metadata"):
        store.read_bytes(uuid4(), lookup=lambda identity: record, max_bytes=100)
    with pytest.raises(ArtifactError, match="invalid_artifact_metadata"):
        store.read_bytes("../outside", lookup=lambda identity: record, max_bytes=100)
    with pytest.raises(ArtifactError, match="invalid_artifact_metadata"):
        read(store, record.model_copy(update={"byte_count": True}))


@pytest.mark.parametrize(
    "mutation,code",
    [
        (b"different byte", "artifact_hash_mismatch"),
        (b"short", "artifact_size_mismatch"),
        (b"original bytes plus more", "artifact_size_mismatch"),
    ],
)
def test_corruption_size_and_hash_mismatch_are_detected(store, mutation, code):
    record = put(store)
    path = store.root / record.internal_locator
    path.chmod(0o600)
    path.write_bytes(mutation)
    with pytest.raises(ArtifactError, match=code):
        read(store, record)


def test_read_metadata_limit_and_expected_digest_cannot_be_bypassed(store):
    record = put(store)
    with pytest.raises(ArtifactError, match="artifact_limit_exceeded"):
        read(store, record, max_bytes=record.byte_count - 1)
    with pytest.raises(ArtifactError, match="artifact_hash_mismatch"):
        read(store, changed(record, content_sha256="0" * 64))
    with pytest.raises(ArtifactError, match="artifact_size_mismatch"):
        read(store, changed(record, byte_count=record.byte_count + 1))


@pytest.mark.parametrize("which", ["root", "ancestor", "pending", "objects", "artifact", "data"])
def test_symlinks_never_redirect_reads_or_writes(tmp_path, which):
    outside = tmp_path / "outside"
    outside.mkdir()
    sentinel = outside / "sentinel"
    sentinel.write_bytes(b"outside remains intact")
    root = tmp_path / "store"
    if which in {"root", "ancestor"}:
        root.symlink_to(outside, target_is_directory=True)
        with pytest.raises(ArtifactError):
            ArtifactStore(root if which == "root" else root / "nested", create=True)
    else:
        with ArtifactStore(root, create=True) as value:
            record = put(value)
            if which in {"pending", "objects"}:
                directory = root / which
                directory.rename(root / f"old-{which}")
                directory.symlink_to(outside, target_is_directory=True)
                with pytest.raises(ArtifactError):
                    put(value)
                if which == "objects":
                    with pytest.raises(ArtifactError):
                        read(value, record)
            else:
                path = root / record.internal_locator
                target = path.parent if which == "artifact" else path
                target.rename(root / f"old-{which}")
                target.symlink_to(
                    outside if which == "artifact" else sentinel,
                    target_is_directory=which == "artifact",
                )
                with pytest.raises(ArtifactError):
                    read(value, record)
    assert sentinel.read_bytes() == b"outside remains intact"
    assert list(outside.iterdir()) == [sentinel]


def test_hardlinks_and_nonregular_files_are_rejected(store):
    record = put(store)
    path = store.root / record.internal_locator
    alias = store.root / "unexpected-hardlink"
    os.link(path, alias)
    with pytest.raises(ArtifactError):
        read(store, record)
    alias.unlink()
    path.unlink()
    path.mkdir()
    with pytest.raises(ArtifactError):
        read(store, record)


def test_uuid_collision_preserves_existing_artifact_and_retains_pending_bytes(store, monkeypatch):
    first = put(store)
    monkeypatch.setattr(artifacts, "uuid4", lambda: first.artifact_id)
    with pytest.raises(ArtifactError, match="artifact_write_failed"):
        put(store, (b"replacement",))
    assert read(store, first) == b"original bytes"
    assert (store.root / "pending" / first.artifact_id.hex / "data").read_bytes() == b"replacement"


def test_concurrent_destination_creation_cannot_clobber_an_existing_file(store, monkeypatch):
    rename = os.rename

    def competing_rename(source, destination, **kwargs):
        competitor = store.root / "objects" / destination
        competitor.mkdir()
        (competitor / "data").write_bytes(b"retained competitor")
        return rename(source, destination, **kwargs)

    monkeypatch.setattr(os, "rename", competing_rename)
    with pytest.raises(ArtifactError, match="artifact_write_failed"):
        put(store)
    assert [path.read_bytes() for path in (store.root / "objects").glob("*/data")] == [
        b"retained competitor"
    ]


def test_short_writes_are_completed_before_hash_verification(store, monkeypatch):
    write = os.write
    monkeypatch.setattr(os, "write", lambda fd, data: write(fd, data[:2]))
    record = put(store, (b"abcdefgh",))
    assert read(store, record) == b"abcdefgh"


def test_verified_file_must_match_the_stream_before_publication(store, monkeypatch):
    fsync = os.fsync

    def corrupt_on_sync(fd):
        fsync(fd)
        if os.fstat(fd).st_mode & 0o170000 == 0o100000:
            os.pwrite(fd, b"X", 0)

    monkeypatch.setattr(os, "fsync", corrupt_on_sync)
    with pytest.raises(ArtifactError, match="artifact_hash_mismatch"):
        put(store)
    assert not list((store.root / "objects").iterdir())


@pytest.mark.parametrize("after_rename", [False, True])
def test_publication_failure_returns_no_record_and_does_not_adopt_orphans(
    store, monkeypatch, after_rename
):
    rename = os.rename
    fsync = os.fsync
    published = False

    def fail_rename(*args, **kwargs):
        nonlocal published
        if not after_rename:
            raise OSError(errno.EXDEV, "secret path must not appear")
        rename(*args, **kwargs)
        published = True

    def fail_sync(fd):
        if published:
            raise OSError("secret path must not appear")
        return fsync(fd)

    monkeypatch.setattr(os, "rename", fail_rename)
    monkeypatch.setattr(os, "fsync", fail_sync)
    with pytest.raises(ArtifactError) as caught:
        put(store)
    assert "secret path" not in str(caught.value)
    retained = store.root / ("objects" if after_rename else "pending")
    assert len(list(retained.glob("*/data"))) == 1
    identity = UUID(next(retained.iterdir()).name)
    with pytest.raises(ArtifactError, match="artifact_not_found"):
        store.read_bytes(identity, lookup=lambda identity: None, max_bytes=100)


def test_abrupt_writer_exit_retains_partial_unreferenced_bytes_without_adoption(tmp_path):
    root = tmp_path / "crash-store"
    script = """
import os
import sys
from pathlib import Path
from extraction_workbench.artifacts import ArtifactStore

def chunks():
    yield b"partial original"
    os._exit(23)

with ArtifactStore(Path(sys.argv[1]), create=True) as store:
    store.put(chunks(), kind="original", media_type="application/pdf", max_bytes=100)
"""
    result = subprocess.run(
        [sys.executable, "-c", script, str(root)], capture_output=True, timeout=10
    )
    assert result.returncode == 23, result.stderr.decode()
    pending = list((root / "pending").glob("*/data"))
    assert len(pending) == 1
    assert pending[0].read_bytes() == b"partial original"
    with ArtifactStore(root) as reopened:
        assert not list((root / "objects").iterdir())
        identity = UUID(pending[0].parent.name)
        record = Artifact(
            artifact_id=identity,
            content_sha256=hashlib.sha256(b"partial original").hexdigest(),
            byte_count=len(b"partial original"),
            kind="original",
            media_type="application/pdf",
            internal_locator=f"objects/{identity.hex}/data",
        )
        with pytest.raises(ArtifactError, match="artifact_not_found"):
            read(reopened, record)
    assert pending[0].exists()


def test_missing_read_root_is_not_created_and_closed_store_rejects_operations(tmp_path):
    root = tmp_path / "missing"
    with pytest.raises(ArtifactError):
        ArtifactStore(root)
    assert not root.exists()
    with ArtifactStore(root, create=True) as value:
        pass
    value.close()
    with pytest.raises(ArtifactError):
        put(value)
