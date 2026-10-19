"""Stream-to-source/document service; container acceptance is not extraction success.

Callers supply trusted configured artifact/journal capabilities and a synchronous byte iterator.
No filenames select paths. No schema initialization, provider invocation or process supervision is
performed here. T016 must supervise blocking producers/native parsing for runtime deadline claims.
"""

import hashlib
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from datetime import UTC, datetime
from tempfile import TemporaryFile
from typing import IO, Literal
from uuid import UUID, uuid4

from pydantic import TypeAdapter, ValidationError

from extraction_workbench.adapters.pdf import ContainerInfo, ObservationError, inspect_container
from extraction_workbench.artifacts import ArtifactError, ArtifactStore
from extraction_workbench.config import ResourceLimits
from extraction_workbench.contracts import (
    Artifact,
    Document,
    NonemptyText,
    SourceObject,
    StrictRecord,
)
from extraction_workbench.storage import Journal, JournalError

_FILENAME = TypeAdapter(NonemptyText)
_CHUNK_BYTES = 64 * 1024


class IngestionError(ValueError):
    """Fixed safe code and observable bounds/IDs, without private bytes or exception details.

    artifact_id identifies a known retained file, possibly already referenced on reuse. It does
    not assert that the file is an orphan. document_id lets callers inspect uncertain publication;
    no automatic retry or universal exactly-once claim follows from a failed response.
    """

    def __init__(
        self,
        code: str,
        *,
        limit_name: str | None = None,
        configured_limit: int | None = None,
        observed_value: int | None = None,
        artifact_id: UUID | None = None,
        document_id: UUID | None = None,
    ) -> None:
        self.code = code
        self.limit_name = limit_name
        self.configured_limit = configured_limit
        self.observed_value = observed_value
        self.artifact_id = artifact_id
        self.document_id = document_id
        super().__init__(code)


class IngestionResult(StrictRecord):
    state: Literal["received"]
    source: SourceObject
    document: Document
    source_reused: bool


def _stage(chunks: Iterable[bytes], stream: IO[bytes], maximum: int) -> tuple[int, str]:
    total, digest = 0, hashlib.sha256()
    try:
        for chunk in chunks:
            if type(chunk) is not bytes:
                raise IngestionError("invalid_upload_stream")
            observed = total + len(chunk)
            if observed > maximum:
                raise IngestionError(
                    "upload_too_large",
                    limit_name="max_upload_bytes",
                    configured_limit=maximum,
                    observed_value=observed,
                )
            try:
                if stream.write(chunk) != len(chunk):
                    raise IngestionError("upload_staging_failed")
            except OSError:
                raise IngestionError("upload_staging_failed") from None
            digest.update(chunk)
            total = observed
    except IngestionError:
        raise
    except Exception:
        raise IngestionError("upload_read_failed") from None
    if total == 0:
        raise IngestionError("empty_upload")
    return total, digest.hexdigest()


def _chunks(stream: IO[bytes]) -> Iterator[bytes]:
    while data := stream.read(_CHUNK_BYTES):
        yield data


def _source_agrees(source: SourceObject, info: ContainerInfo) -> None:
    if (
        source.content_sha256,
        source.byte_count,
        source.detected_media_type,
        source.page_count,
    ) != (
        info.source_sha256,
        info.byte_count,
        info.media_type,
        info.page_count,
    ):
        raise IngestionError("source_metadata_conflict")


def _artifact_agrees(artifact: Artifact, source: SourceObject) -> None:
    if (
        artifact.artifact_id,
        artifact.content_sha256,
        artifact.byte_count,
        artifact.media_type,
    ) != (
        source.artifact_id,
        source.content_sha256,
        source.byte_count,
        source.detected_media_type,
    ):
        raise IngestionError("source_metadata_conflict")


@dataclass(frozen=True)
class Ingester:
    artifacts: ArtifactStore
    journal: Journal
    limits: ResourceLimits

    def __post_init__(self) -> None:
        object.__setattr__(self, "limits", ResourceLimits.model_validate(self.limits))

    def ingest(
        self,
        chunks: Iterable[bytes],
        *,
        original_filename: str,
        claimed_byte_count: int | None = None,
    ) -> IngestionResult:
        """Accept validated original bytes and a fresh upload/document identity.

        claimed_byte_count is only a transport hint: actual stream counts enforce the bound.
        Filename metadata is retained literally and must be escaped by later display adapters.
        Only this call's unnamed private staging file is automatically closed/discarded. Published
        immutable files, including failed-transaction orphans, are never removed here.
        """
        limits = ResourceLimits.model_validate(self.limits)
        try:
            filename = _FILENAME.validate_python(original_filename, strict=True)
            if claimed_byte_count is not None and (
                type(claimed_byte_count) is not int or claimed_byte_count < 0
            ):
                raise IngestionError("invalid_upload_metadata")
        except ValidationError:
            raise IngestionError("invalid_upload_metadata") from None

        artifact: Artifact | None = None
        document: Document | None = None
        try:
            # Private unlinked staging, bounded before every write; no unbounded list/join/read.
            with TemporaryFile(mode="w+b") as staged:
                total, digest = _stage(chunks, staged, limits.max_upload_bytes)
                staged.flush()
                staged.seek(0)
                snapshot = staged.read(total + 1)
                if len(snapshot) != total or hashlib.sha256(snapshot).hexdigest() != digest:
                    raise IngestionError("upload_staging_failed")
                info = ContainerInfo.model_validate(inspect_container(snapshot, limits))
                if (info.source_sha256, info.byte_count) != (digest, total):
                    raise IngestionError("invalid_inspection_result")
                prior = self.journal.get_source(digest)
                reused = prior is not None
                if prior is not None:
                    source = SourceObject.model_validate(prior)
                    _source_agrees(source, info)
                    known = self.journal.get_artifact(source.artifact_id)
                    if known is None:
                        raise IngestionError("source_artifact_missing")
                    artifact = Artifact.model_validate(known)
                    _artifact_agrees(artifact, source)
                    saved = self.artifacts.read_bytes(
                        source.artifact_id,
                        lookup=self.journal.get_artifact,
                        max_bytes=limits.max_upload_bytes,
                    )
                    if saved != snapshot:
                        raise IngestionError("source_content_conflict")
                else:
                    staged.seek(0)
                    artifact = self.artifacts.put(
                        _chunks(staged),
                        kind="original",
                        media_type=info.media_type,
                        max_bytes=limits.max_upload_bytes,
                        expected_sha256=digest,
                        expected_byte_count=total,
                    )
                    source = SourceObject(
                        content_sha256=digest,
                        byte_count=total,
                        detected_media_type=info.media_type,
                        artifact_id=artifact.artifact_id,
                        page_count=info.page_count,
                    )
                    _artifact_agrees(artifact, source)

                document = Document(
                    document_id=uuid4(),
                    source_sha256=digest,
                    original_filename=filename,
                    created_at=datetime.now(UTC),
                )
                selected = artifact

                def verify(record: Artifact) -> bytes:
                    if record != selected:
                        raise ArtifactError("invalid_artifact_metadata")
                    return self.artifacts.read_bytes(
                        record.artifact_id,
                        lookup=lambda identity: (
                            selected if identity == selected.artifact_id else None
                        ),
                        max_bytes=limits.max_upload_bytes,
                    )

                # Verification precedes a short existing journal transaction; no filesystem/DB
                # atomicity, silent retries, source rewrites, cleanup or attempt creation.
                self.journal.add_document(source, document, artifact, verify=verify)
                return IngestionResult(
                    state="received", source=source, document=document, source_reused=reused
                )
        except IngestionError as error:
            error.artifact_id = artifact.artifact_id if artifact is not None else None
            error.document_id = document.document_id if document is not None else None
            raise
        except ObservationError as error:
            raise IngestionError(
                error.code,
                limit_name=error.limit_name,
                configured_limit=error.configured_limit,
                observed_value=error.observed_value,
            ) from None
        except (ArtifactError, JournalError) as error:
            raise IngestionError(
                error.code,
                artifact_id=artifact.artifact_id if artifact is not None else None,
                document_id=document.document_id if document is not None else None,
            ) from None
        except OSError:
            raise IngestionError(
                "upload_staging_failed",
                artifact_id=artifact.artifact_id if artifact is not None else None,
                document_id=document.document_id if document is not None else None,
            ) from None
        except Exception:
            raise IngestionError(
                "ingestion_failed",
                artifact_id=artifact.artifact_id if artifact is not None else None,
                document_id=document.document_id if document is not None else None,
            ) from None
