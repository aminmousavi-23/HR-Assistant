from collections.abc import Collection, Sequence
from types import TracebackType
from typing import Protocol, Self
from uuid import UUID

from hr_assistant.domain.documents import Chunk, Document, DocumentVersion, VersionStatus


class DocumentRepository(Protocol):
    async def get_by_key(self, document_key: str) -> Document | None: ...

    async def get_document(self, document_id: UUID) -> Document | None: ...

    async def add(self, document: Document) -> None: ...

    async def add_version(self, version: DocumentVersion) -> None: ...

    async def update_version(self, version: DocumentVersion) -> None: ...

    async def get_version(self, version_id: UUID) -> DocumentVersion | None: ...

    async def latest_version(self, document_id: UUID) -> DocumentVersion | None:
        """The version with the highest version number, or None."""
        ...

    async def list_versions(
        self,
        *,
        document_id: UUID | None = None,
        statuses: Collection[VersionStatus] | None = None,
    ) -> list[DocumentVersion]:
        """Versions ordered by (document, version number), optionally filtered."""
        ...

    async def find_by_checksum(self, checksum: str) -> tuple[Document, DocumentVersion] | None:
        """Any registered version whose raw file has this SHA-256 checksum."""
        ...


class ChunkRepository(Protocol):
    async def replace_for_version(self, version_id: UUID, chunks: Sequence[Chunk]) -> None:
        """Delete the version's existing chunks and store the new ones (idempotent)."""
        ...

    async def list_for_version(self, version_id: UUID) -> list[Chunk]:
        """The version's chunks ordered by ordinal."""
        ...

    async def count_for_version(self, version_id: UUID) -> int: ...


class UnitOfWork(Protocol):
    """One database transaction. Nothing is persisted unless `commit()` is called."""

    @property
    def documents(self) -> DocumentRepository: ...

    @property
    def chunks(self) -> ChunkRepository: ...

    async def __aenter__(self) -> Self: ...

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None: ...

    async def commit(self) -> None: ...
