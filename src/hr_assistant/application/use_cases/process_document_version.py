import asyncio
import logging
from collections.abc import Callable
from dataclasses import dataclass, replace
from uuid import UUID

from hr_assistant.application.errors import (
    EmptyDocumentError,
    UnsupportedFileTypeError,
    VersionNotFoundError,
)
from hr_assistant.application.parser_registry import ParserRegistry
from hr_assistant.application.ports.blob_store import BlobStore
from hr_assistant.application.ports.clock import Clock
from hr_assistant.application.ports.job_queue import JobQueue
from hr_assistant.application.ports.repositories import UnitOfWork
from hr_assistant.domain.documents import (
    ChunkingConfig,
    DocumentVersion,
    VersionStatus,
    chunk_document,
)
from hr_assistant.domain.text import NORMALIZER_VERSION

logger = logging.getLogger(__name__)

_ALREADY_DONE = frozenset(
    {VersionStatus.CHUNKED, VersionStatus.ACTIVE, VersionStatus.SUPERSEDED, VersionStatus.DELETED}
)


@dataclass(frozen=True, slots=True)
class ProcessingResult:
    version_id: UUID
    status: VersionStatus
    chunk_count: int = 0
    duplicates_dropped: int = 0
    error: str | None = None


class ProcessDocumentVersion:
    """Parses a registered version, chunks it and stores the chunks.

    Idempotent: the queue delivers at-least-once, so running it twice is safe. Parse problems are
    recorded on the version (status FAILED) instead of being raised, so the job is not retried
    forever.
    """

    def __init__(
        self,
        *,
        uow_factory: Callable[[], UnitOfWork],
        blob_store: BlobStore,
        parsers: ParserRegistry,
        clock: Clock,
        chunking: ChunkingConfig,
        job_queue: JobQueue,
    ) -> None:
        self._uow_factory = uow_factory
        self._blob_store = blob_store
        self._parsers = parsers
        self._clock = clock
        self._chunking = chunking
        self._job_queue = job_queue

    async def execute(self, version_id: UUID, *, enqueue_indexing: bool = True) -> ProcessingResult:
        async with self._uow_factory() as uow:
            version = await uow.documents.get_version(version_id)
            if version is None:
                raise VersionNotFoundError(version_id)
            if version.status in _ALREADY_DONE:
                return ProcessingResult(version_id, version.status, version.chunk_count)
            version = replace(version, status=VersionStatus.PROCESSING, error=None)
            await uow.documents.update_version(version)
            await uow.commit()

        try:
            content = await self._blob_store.get(version.checksum)
            parser = self._parsers.for_filename(version.filename)
            if parser is None:
                raise UnsupportedFileTypeError("", self._parsers.supported_extensions)
            parsed = await asyncio.to_thread(parser.parse, content, filename=version.filename)
            result = chunk_document(parsed, version_id=version.id, config=self._chunking)
            if not result.chunks:
                raise EmptyDocumentError("no extractable text found in the document")
        except Exception as exc:
            return await self._fail(version, exc)

        warnings = list(parsed.warnings)
        if result.duplicates_dropped:
            warnings.append(f"{result.duplicates_dropped} duplicate chunk(s) dropped")
        done = replace(
            version,
            status=VersionStatus.CHUNKED,
            chunk_count=len(result.chunks),
            parser_name=parsed.parser_name,
            normalizer_version=NORMALIZER_VERSION,
            chunker_version=self._chunking.signature,
            warnings=tuple(warnings),
            error=None,
            processed_at=self._clock.now(),
        )
        async with self._uow_factory() as uow:
            await uow.chunks.replace_for_version(version.id, result.chunks)
            await uow.documents.update_version(done)
            await uow.commit()
        if enqueue_indexing:
            await self._job_queue.enqueue_index_version(version.id)
        return ProcessingResult(
            version.id, VersionStatus.CHUNKED, len(result.chunks), result.duplicates_dropped
        )

    async def _fail(self, version: DocumentVersion, exc: Exception) -> ProcessingResult:
        message = f"{type(exc).__name__}: {str(exc)[:300]}"
        logger.warning("ingestion.failed version_id=%s error=%s", version.id, message)
        failed = replace(
            version,
            status=VersionStatus.FAILED,
            error=message,
            processed_at=self._clock.now(),
        )
        async with self._uow_factory() as uow:
            await uow.documents.update_version(failed)
            await uow.commit()
        return ProcessingResult(version.id, VersionStatus.FAILED, error=message)
