"""Bounded immutable artifacts in a trusted operator-selected local root.

Only trusted journal metadata may resolve an ID. Paths never come from filenames,
HTTP or model output. A private nonempty directory is atomically renamed after its
data is flushed and verified. Existing published directories cannot be overwritten.
Files/orphans are retained; database association and candidate publication are T006.
"""

import hashlib
import os
import re
import stat
from collections.abc import Callable, Iterable, Iterator
from contextlib import ExitStack, contextmanager
from pathlib import Path
from types import TracebackType
from typing import Literal, Self
from uuid import UUID, uuid4

from pydantic import ValidationError

from extraction_workbench.contracts import Artifact

ArtifactLookup = Callable[[UUID], Artifact | None]
ArtifactErrorCode = Literal[
    "invalid_artifact_locator",
    "invalid_artifact_metadata",
    "artifact_not_found",
    "artifact_limit_exceeded",
    "artifact_size_mismatch",
    "artifact_hash_mismatch",
    "artifact_write_failed",
    "artifact_read_failed",
]
_DIRECTORY_FLAGS = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
_READ_FLAGS = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
_CHUNK_BYTES = 64 * 1024


class ArtifactError(ValueError):
    """Safe error code; never includes original bytes, locators or OS diagnostics."""

    def __init__(self, code: ArtifactErrorCode) -> None:
        self.code = code
        super().__init__(code)


def _maximum(value: int) -> None:
    if not isinstance(value, int) or isinstance(value, bool) or value <= 0:
        raise ArtifactError("invalid_artifact_metadata")


def _open_directory(parent: int, name: str, *, create: bool = False) -> int:
    if create:
        try:
            os.mkdir(name, mode=0o700, dir_fd=parent)
        except FileExistsError:
            pass
        else:
            os.fsync(parent)
    return os.open(name, _DIRECTORY_FLAGS, dir_fd=parent)


@contextmanager
def _directory(parent: int, name: str, *, create: bool = False) -> Iterator[int]:
    descriptor = _open_directory(parent, name, create=create)
    try:
        yield descriptor
    finally:
        os.close(descriptor)


def _locator(identity: UUID) -> str:
    return f"objects/{identity.hex}/data"


def _record(identity: UUID, digest: str, size: int, kind: str, media_type: str) -> Artifact:
    try:
        return Artifact(
            artifact_id=identity,
            content_sha256=digest,
            byte_count=size,
            kind=kind,
            media_type=media_type,
            internal_locator=_locator(identity),
        )
    except ValidationError:
        raise ArtifactError("invalid_artifact_metadata") from None


def _verified_bytes(descriptor: int, record: Artifact, maximum: int, *, collect: bool) -> bytes:
    """Check actual bytes on a pinned regular-file descriptor, before returning any content."""
    before = os.fstat(descriptor)
    if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
        raise ArtifactError("invalid_artifact_locator")
    if record.byte_count > maximum:
        raise ArtifactError("artifact_limit_exceeded")
    if before.st_size != record.byte_count:
        raise ArtifactError("artifact_size_mismatch")
    os.lseek(descriptor, 0, os.SEEK_SET)
    digest = hashlib.sha256()
    total = 0
    result = bytearray() if collect else None
    while True:
        chunk = os.read(descriptor, min(_CHUNK_BYTES, record.byte_count - total + 1))
        if not chunk:
            break
        total += len(chunk)
        if total > record.byte_count:
            raise ArtifactError("artifact_size_mismatch")
        digest.update(chunk)
        if result is not None:
            result.extend(chunk)
    if total != record.byte_count:
        raise ArtifactError("artifact_size_mismatch")
    if digest.hexdigest() != record.content_sha256:
        raise ArtifactError("artifact_hash_mismatch")
    after = os.fstat(descriptor)
    if (
        before.st_dev,
        before.st_ino,
        before.st_size,
        before.st_mtime_ns,
        before.st_ctime_ns,
        before.st_nlink,
    ) != (
        after.st_dev,
        after.st_ino,
        after.st_size,
        after.st_mtime_ns,
        after.st_ctime_ns,
        after.st_nlink,
    ):
        raise ArtifactError("artifact_read_failed")
    return bytes(result) if result is not None else b""


class ArtifactStore:
    """Context-managed directory capability. No deletion, replacement, discovery or adoption API.

    Default opening is read-only with respect to directory creation. create=True is an explicit
    operator setup action. Component-by-component O_NOFOLLOW opens pin directories against path
    substitution; returned bytes are verified snapshots, not paths for callers to reopen.
    The owning OS user can still tamper with files; each read therefore rechecks integrity.
    """

    def __init__(self, root: Path, *, create: bool = False) -> None:
        self._root_fd: int | None = None
        if not isinstance(root, Path) or not root.is_absolute() or ".." in root.parts:
            raise ArtifactError("invalid_artifact_locator")
        self._root_path = root
        descriptor = os.open(root.anchor, _DIRECTORY_FLAGS)
        try:
            for component in root.parts[1:]:
                child = _open_directory(descriptor, component, create=create)
                os.close(descriptor)
                descriptor = child
        except OSError:
            os.close(descriptor)
            raise ArtifactError("invalid_artifact_locator") from None
        self._root_fd = descriptor

    @property
    def root(self) -> Path:
        return self._root_path

    def _descriptor(self) -> int:
        if self._root_fd is None:
            raise ArtifactError("invalid_artifact_locator")
        return self._root_fd

    def __enter__(self) -> Self:
        self._descriptor()
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self.close()

    def close(self) -> None:
        if self._root_fd is not None:
            os.close(self._root_fd)
            self._root_fd = None

    def put(
        self,
        chunks: Iterable[bytes],
        *,
        kind: str,
        media_type: str,
        max_bytes: int,
        expected_sha256: str | None = None,
        expected_byte_count: int | None = None,
    ) -> Artifact:
        """Publish complete bytes; errors/interruptions retain unreferenced pending/final files.

        max_bytes must come from the selected policy for this artifact kind. It is not inferred
        from a source/model filename or an untrusted claimed length. Empty generic artifacts are
        valid; ingest must separately enforce SourceObject/container requirements.
        """
        _maximum(max_bytes)
        if expected_byte_count is not None and (
            not isinstance(expected_byte_count, int)
            or isinstance(expected_byte_count, bool)
            or not 0 <= expected_byte_count <= max_bytes
        ):
            raise ArtifactError("invalid_artifact_metadata")
        if expected_sha256 is not None and (
            not isinstance(expected_sha256, str)
            or not re.fullmatch(r"[a-f0-9]{64}", expected_sha256)
        ):
            raise ArtifactError("invalid_artifact_metadata")
        identity = uuid4()
        seed = _record(identity, "0" * 64, 0, kind, media_type)
        try:
            with ExitStack() as stack:
                root = self._descriptor()
                objects = stack.enter_context(_directory(root, "objects", create=True))
                pending = stack.enter_context(_directory(root, "pending", create=True))
                if len({os.fstat(fd).st_dev for fd in (root, objects, pending)}) != 1:
                    raise ArtifactError("artifact_write_failed")
                os.mkdir(identity.hex, mode=0o700, dir_fd=pending)
                os.fsync(pending)
                temporary = stack.enter_context(_directory(pending, identity.hex))
                descriptor = os.open(
                    "data",
                    os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                    0o600,
                    dir_fd=temporary,
                )
                try:
                    digest = hashlib.sha256()
                    total = 0
                    for chunk in chunks:
                        if not isinstance(chunk, bytes):
                            raise ArtifactError("invalid_artifact_metadata")
                        if total + len(chunk) > max_bytes:
                            raise ArtifactError("artifact_limit_exceeded")
                        remaining = memoryview(chunk)
                        while remaining:
                            written = os.write(descriptor, remaining)
                            if written <= 0:
                                raise ArtifactError("artifact_write_failed")
                            remaining = remaining[written:]
                        digest.update(chunk)
                        total += len(chunk)
                    if expected_byte_count is not None and total != expected_byte_count:
                        raise ArtifactError("artifact_size_mismatch")
                    if expected_sha256 is not None and digest.hexdigest() != expected_sha256:
                        raise ArtifactError("artifact_hash_mismatch")
                    record = _record(
                        identity, digest.hexdigest(), total, seed.kind, seed.media_type
                    )
                    os.fchmod(descriptor, 0o400)
                    os.fsync(descriptor)
                    _verified_bytes(descriptor, record, max_bytes, collect=False)
                    named = os.stat("data", dir_fd=temporary, follow_symlinks=False)
                    opened = os.fstat(descriptor)
                    if (named.st_dev, named.st_ino) != (opened.st_dev, opened.st_ino):
                        raise ArtifactError("invalid_artifact_locator")
                finally:
                    os.close(descriptor)
                os.fsync(temporary)
                try:
                    os.stat(identity.hex, dir_fd=objects, follow_symlinks=False)
                except FileNotFoundError:
                    pass
                else:
                    raise ArtifactError("artifact_write_failed")
                # A completed destination is nonempty: POSIX directory rename cannot replace it,
                # including a concurrent writer that wins after the existence check above.
                os.rename(identity.hex, identity.hex, src_dir_fd=pending, dst_dir_fd=objects)
                os.fsync(objects)
                os.fsync(pending)
                return record
        except ArtifactError:
            raise
        except Exception:
            raise ArtifactError("artifact_write_failed") from None

    def read_bytes(self, artifact_id: UUID, *, lookup: ArtifactLookup, max_bytes: int) -> bytes:
        """Resolve only trusted journal metadata and return a bounded verified byte snapshot.

        lookup must be scoped/authorized by the service/journal, never supplied by HTTP/model
        input. No directory scan turns a complete or partial orphan into a referenced artifact.
        """
        _maximum(max_bytes)
        if not isinstance(artifact_id, UUID):
            raise ArtifactError("invalid_artifact_metadata")
        try:
            candidate = lookup(artifact_id)
            if candidate is None:
                raise ArtifactError("artifact_not_found")
            try:
                record = Artifact.model_validate(candidate)
            except ValidationError:
                raise ArtifactError("invalid_artifact_metadata") from None
            if record.artifact_id != artifact_id:
                raise ArtifactError("invalid_artifact_metadata")
            if record.internal_locator != _locator(artifact_id):
                raise ArtifactError("invalid_artifact_locator")
            if record.byte_count > max_bytes:
                raise ArtifactError("artifact_limit_exceeded")
            with ExitStack() as stack:
                objects = stack.enter_context(_directory(self._descriptor(), "objects"))
                directory = stack.enter_context(_directory(objects, artifact_id.hex))
                descriptor = os.open("data", _READ_FLAGS, dir_fd=directory)
                try:
                    return _verified_bytes(descriptor, record, max_bytes, collect=True)
                finally:
                    os.close(descriptor)
        except ArtifactError:
            raise
        except FileNotFoundError:
            raise ArtifactError("artifact_not_found") from None
        except Exception:
            raise ArtifactError("artifact_read_failed") from None
