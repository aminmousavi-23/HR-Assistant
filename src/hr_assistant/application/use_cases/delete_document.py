from collections.abc import Callable
from dataclasses import dataclass, replace

from hr_assistant.application.errors import DocumentNotFoundError
from hr_assistant.application.ports.chunk_index import ChunkIndex
from hr_assistant.application.ports.clock import Clock
from hr_assistant.application.ports.content_epoch import ContentEpoch
from hr_assistant.application.ports.repositories import UnitOfWork
from hr_assistant.domain.documents import VersionStatus


@dataclass(frozen=True, slots=True)
class DeletionResult:
    document_key: str
    versions_deleted: int


class DeleteDocument:
    """Removes a document from search and deletes its chunk text.

    Two phases: the database is tombstoned first (versions become 'deleted', chunk rows are
    removed), then the vectors are deleted from the index, then the content epoch changes so no
    cached answer survives. If the index step fails, re-running the command finishes the job.
    The raw uploaded file stays in the blob store (it may be shared by other versions); purging
    blobs is an operational task.
    """

    def __init__(
        self,
        *,
        uow_factory: Callable[[], UnitOfWork],
        index: ChunkIndex,
        epoch: ContentEpoch,
        clock: Clock,
    ) -> None:
        self._uow_factory = uow_factory
        self._index = index
        self._epoch = epoch
        self._clock = clock

    async def execute(self, document_key: str) -> DeletionResult:
        async with self._uow_factory() as uow:
            document = await uow.documents.get_by_key(document_key)
            if document is None:
                raise DocumentNotFoundError(document_key)
            versions = await uow.documents.list_versions(document_id=document.id)
            deleted = 0
            for version in versions:
                if version.status is not VersionStatus.DELETED:
                    deleted += 1
                await uow.chunks.replace_for_version(version.id, [])
                await uow.documents.update_version(
                    replace(
                        version,
                        status=VersionStatus.DELETED,
                        chunk_count=0,
                        processed_at=self._clock.now(),
                    )
                )
            await uow.commit()
        await self._index.delete_document(document.id)
        await self._epoch.bump()
        return DeletionResult(document_key, deleted)
