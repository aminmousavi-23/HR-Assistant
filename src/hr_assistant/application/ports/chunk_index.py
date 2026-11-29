from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from enum import StrEnum
from typing import Protocol
from uuid import UUID

from hr_assistant.domain.access import AclSpec, Principal
from hr_assistant.domain.documents import Chunk
from hr_assistant.domain.indexing import IndexProfile, SparseVector


class SearchMode(StrEnum):
    """Which retrievers run. `dense` and `sparse` return raw similarity scores (useful for
    thresholds and for comparing retrievers); `hybrid` fuses both with rank fusion."""

    HYBRID = "hybrid"
    DENSE = "dense"
    SPARSE = "sparse"


@dataclass(frozen=True, slots=True)
class IndexedChunk:
    """Everything stored in the index for one chunk."""

    chunk: Chunk
    document_id: UUID
    document_key: str
    title: str
    version_number: int
    version_label: str | None
    doc_type: str
    department: str
    acl: AclSpec
    status: str  # only "active" chunks are searchable
    effective_from: date
    effective_to: date | None
    normalizer_version: str
    chunker_version: str
    dense: Sequence[float]
    sparse: SparseVector


@dataclass(frozen=True, slots=True)
class SearchQuery:
    dense: Sequence[float]
    sparse: SparseVector
    principal: Principal
    today: date
    limit: int = 8
    candidates: int = 40  # per retriever (dense and sparse) before rank fusion
    mode: SearchMode = SearchMode.HYBRID


@dataclass(frozen=True, slots=True)
class SearchHit:
    chunk_id: UUID
    score: float
    document_key: str
    title: str
    version_number: int
    section_path: tuple[str, ...]
    page_start: int | None
    page_end: int | None
    text: str
    normalized_text: str
    language: str
    acl: AclSpec
    status: str
    effective_from: date
    effective_to: date | None


class ChunkIndex(Protocol):
    """Hybrid (dense + sparse) vector index. All reads and writes go through the live alias unless
    a collection name is given explicitly."""

    async def live_collection(self) -> str | None:
        """Name of the collection the live alias points to, or None if there is none yet."""
        ...

    async def create_collection(self, profile: IndexProfile) -> str:
        """Create the profile's collection with its payload indexes (idempotent)."""
        ...

    async def switch_live(self, collection: str) -> str | None:
        """Atomically point the live alias at `collection`; returns the previous target."""
        ...

    async def drop_collection(self, collection: str) -> None: ...

    async def upsert(
        self, items: Sequence[IndexedChunk], *, collection: str | None = None
    ) -> None: ...

    async def set_version_state(
        self, *, version_id: UUID, status: str, effective_from: date, effective_to: date | None
    ) -> None:
        """Update the status and validity window on every chunk of a version in the live index."""
        ...

    async def delete_document(self, document_id: UUID) -> None: ...

    async def search(self, query: SearchQuery) -> list[SearchHit]:
        """Hybrid search. The access filter (role, department, status, validity window) MUST be
        applied inside the index query, not after it."""
        ...

    async def count(self, *, version_id: UUID | None = None) -> int: ...
