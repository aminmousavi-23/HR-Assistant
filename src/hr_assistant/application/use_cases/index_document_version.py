import logging
from collections.abc import Callable
from dataclasses import dataclass, replace
from uuid import UUID

from hr_assistant.application.chunk_index_builder import ChunkIndexBuilder
from hr_assistant.application.errors import (
    IndexingError,
    IndexProfileMismatchError,
    NotReadyForIndexingError,
    VersionNotFoundError,
)
from hr_assistant.application.ports.chunk_index import ChunkIndex
from hr_assistant.application.ports.clock import Clock
from hr_assistant.application.ports.content_epoch import ContentEpoch
from hr_assistant.application.ports.repositories import UnitOfWork
from hr_assistant.domain.documents import VersionStatus
from hr_assistant.domain.indexing import IndexProfile, plan_activation

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class IndexingResult:
    version_id: UUID
    collection: str
    chunks_indexed: int
    embedded_new: int
    status: VersionStatus


class IndexDocumentVersion:
    """Embeds and indexes a chunked version, then activates it.

    Order matters for safety: vectors are written first (not searchable yet), then the database
    marks the version active and closes the validity window of the previous version, and only then
    the index payload flips to searchable. A crash in between leaves the version 'chunked' or
    'active' in the database, and re-running this use case repairs the index (it is idempotent and
    the embedding cache makes it cheap).
    """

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

    async def ensure_live_collection(self) -> str:
        live = await self._index.live_collection()
        if live is None:
            live = await self._index.create_collection(self._profile)
            await self._index.switch_live(live)
        elif live != self._profile.collection_name:
            raise IndexProfileMismatchError(live, self._profile.collection_name)
        return live

    async def execute(self, version_id: UUID) -> IndexingResult:
        async with self._uow_factory() as uow:
            version = await uow.documents.get_version(version_id)
            if version is None:
                raise VersionNotFoundError(version_id)
            if version.status not in (VersionStatus.CHUNKED, VersionStatus.ACTIVE):
                raise NotReadyForIndexingError(version_id, version.status.value)
            document = await uow.documents.get_document(version.document_id)
            chunks = await uow.chunks.list_for_version(version.id)
        if document is None:
            raise VersionNotFoundError(version_id)

        collection = await self.ensure_live_collection()
        now = self._clock.now()
        try:
            built = await self._builder.build(
                document=document, version=version, chunks=chunks, today=now.date()
            )
            await self._index.upsert(built.items, collection=collection)
        except Exception as exc:
            await self._record_error(version_id, exc)
            raise IndexingError(f"{type(exc).__name__}: {exc}") from exc

        async with self._uow_factory() as uow:
            active = await uow.documents.list_versions(
                document_id=document.id, statuses=[VersionStatus.ACTIVE]
            )
            plan = plan_activation(version, active, now.date())
            activated = replace(
                plan.activated, index_collection=collection, indexed_at=now, error=None
            )
            await uow.documents.update_version(activated)
            for other in plan.changed_others:
                await uow.documents.update_version(other)
            await uow.commit()

        for changed in (activated, *plan.changed_others):
            window = changed.metadata
            await self._index.set_version_state(
                version_id=changed.id,
                status=changed.status.value,
                effective_from=window.effective_from or now.date(),
                effective_to=window.effective_to,
            )
        await self._epoch.bump()
        logger.info("indexing.done version_id=%s chunks=%s", version_id, len(built.items))
        return IndexingResult(
            version_id, collection, len(built.items), built.embedded, VersionStatus.ACTIVE
        )

    async def _record_error(self, version_id: UUID, exc: Exception) -> None:
        async with self._uow_factory() as uow:
            current = await uow.documents.get_version(version_id)
            if current is not None:
                message = f"index: {type(exc).__name__}: {str(exc)[:300]}"
                await uow.documents.update_version(replace(current, error=message))
                await uow.commit()
