from collections.abc import Callable
from dataclasses import dataclass, replace

from hr_assistant.application.chunk_index_builder import ChunkIndexBuilder
from hr_assistant.application.ports.chunk_index import ChunkIndex
from hr_assistant.application.ports.clock import Clock
from hr_assistant.application.ports.content_epoch import ContentEpoch
from hr_assistant.application.ports.repositories import UnitOfWork
from hr_assistant.domain.documents import VersionStatus
from hr_assistant.domain.indexing import IndexProfile

_REINDEXED = (VersionStatus.CHUNKED, VersionStatus.ACTIVE, VersionStatus.SUPERSEDED)


@dataclass(frozen=True, slots=True)
class ReindexResult:
    collection: str
    previous_collection: str | None
    versions: int
    chunks: int
    dropped_previous: bool


class ReindexCorpus:
    """Blue/green re-indexing: builds the collection for the current profile next to the live one,
    fills it from the stored chunks, and only then switches the live alias. Searches keep working
    on the old collection until the switch. Safe to re-run (the embedding cache and idempotent
    upserts make a resumed run cheap)."""

    def __init__(
        self,
        *,
        uow_factory: Callable[[], UnitOfWork],
        builder: ChunkIndexBuilder,
        index: ChunkIndex,
        epoch: ContentEpoch,
        clock: Clock,
        profile: IndexProfile,
    ) -> None:
        self._uow_factory = uow_factory
        self._builder = builder
        self._index = index
        self._epoch = epoch
        self._clock = clock
        self._profile = profile

    async def execute(self, *, drop_previous: bool = False) -> ReindexResult:
        collection = await self._index.create_collection(self._profile)
        now = self._clock.now()

        async with self._uow_factory() as uow:
            versions = await uow.documents.list_versions(statuses=_REINDEXED)

        total_chunks = 0
        for version in versions:
            async with self._uow_factory() as uow:
                document = await uow.documents.get_document(version.document_id)
                chunks = await uow.chunks.list_for_version(version.id)
            if document is None or not chunks:
                continue
            built = await self._builder.build(
                document=document, version=version, chunks=chunks, today=now.date()
            )
            await self._index.upsert(built.items, collection=collection)
            total_chunks += len(built.items)

        previous = await self._index.switch_live(collection)
        async with self._uow_factory() as uow:
            for version in versions:
                await uow.documents.update_version(
                    replace(version, index_collection=collection, indexed_at=now)
                )
            await uow.commit()

        dropped = False
        if drop_previous and previous and previous != collection:
            await self._index.drop_collection(previous)
            dropped = True
        await self._epoch.bump()
        return ReindexResult(collection, previous, len(versions), total_chunks, dropped)
