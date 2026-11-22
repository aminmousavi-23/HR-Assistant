"""In-memory fakes of the application ports, shared by the use-case tests."""

import hashlib
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import UTC, date, datetime
from types import TracebackType
from typing import Self
from uuid import UUID

from hr_assistant.application.ports.chunk_index import IndexedChunk, SearchHit, SearchQuery
from hr_assistant.domain.access import can_read
from hr_assistant.domain.documents import (
    Block,
    BlockKind,
    Chunk,
    Document,
    DocumentVersion,
    ParsedDocument,
    VersionStatus,
)
from hr_assistant.domain.indexing import IndexProfile

NOW = datetime(2026, 11, 17, 9, 0, tzinfo=UTC)


class FixedClock:
    def now(self) -> datetime:
        return NOW


@dataclass
class Store:
    documents: dict[UUID, Document] = field(default_factory=dict)
    versions: dict[UUID, DocumentVersion] = field(default_factory=dict)
    chunks: dict[UUID, list[Chunk]] = field(default_factory=dict)
    blobs: dict[str, bytes] = field(default_factory=dict)
    queued: list[UUID] = field(default_factory=list)
    index_queued: list[UUID] = field(default_factory=list)


class FakeDocuments:
    def __init__(self, store: Store) -> None:
        self._s = store

    async def get_by_key(self, document_key: str) -> Document | None:
        return next((d for d in self._s.documents.values() if d.document_key == document_key), None)

    async def get_document(self, document_id: UUID) -> Document | None:
        return self._s.documents.get(document_id)

    async def add(self, document: Document) -> None:
        self._s.documents[document.id] = document

    async def add_version(self, version: DocumentVersion) -> None:
        self._s.versions[version.id] = version

    async def update_version(self, version: DocumentVersion) -> None:
        self._s.versions[version.id] = version

    async def get_version(self, version_id: UUID) -> DocumentVersion | None:
        return self._s.versions.get(version_id)

    async def latest_version(self, document_id: UUID) -> DocumentVersion | None:
        versions = [v for v in self._s.versions.values() if v.document_id == document_id]
        return max(versions, key=lambda v: v.version_number, default=None)

    async def list_versions(
        self,
        *,
        document_id: UUID | None = None,
        statuses: Collection[VersionStatus] | None = None,
    ) -> list[DocumentVersion]:
        found = [
            v
            for v in self._s.versions.values()
            if (document_id is None or v.document_id == document_id)
            and (statuses is None or v.status in statuses)
        ]
        return sorted(found, key=lambda v: (str(v.document_id), v.version_number))

    async def find_by_checksum(self, checksum: str) -> tuple[Document, DocumentVersion] | None:
        for version in self._s.versions.values():
            if version.checksum == checksum:
                return self._s.documents[version.document_id], version
        return None


class FakeChunks:
    def __init__(self, store: Store) -> None:
        self._s = store

    async def replace_for_version(self, version_id: UUID, chunks: Sequence[Chunk]) -> None:
        self._s.chunks[version_id] = list(chunks)

    async def list_for_version(self, version_id: UUID) -> list[Chunk]:
        return list(self._s.chunks.get(version_id, []))

    async def count_for_version(self, version_id: UUID) -> int:
        return len(self._s.chunks.get(version_id, []))


class FakeUow:
    def __init__(self, store: Store) -> None:
        self._documents = FakeDocuments(store)
        self._chunks = FakeChunks(store)

    @property
    def documents(self) -> FakeDocuments:
        return self._documents

    @property
    def chunks(self) -> FakeChunks:
        return self._chunks

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        return None

    async def commit(self) -> None:
        return None


class FakeBlobStore:
    def __init__(self, store: Store) -> None:
        self._s = store

    async def put(self, key: str, content: bytes) -> None:
        self._s.blobs[key] = content

    async def get(self, key: str) -> bytes:
        return self._s.blobs[key]


class FakeQueue:
    def __init__(self, store: Store) -> None:
        self._s = store

    async def enqueue_process_version(self, version_id: UUID) -> None:
        self._s.queued.append(version_id)

    async def enqueue_index_version(self, version_id: UUID) -> None:
        self._s.index_queued.append(version_id)


@dataclass
class StubParser:
    """Parses `# heading`, `## heading` and paragraphs from the text, or returns fixed blocks."""

    name: str = "stub"
    extensions: frozenset[str] = frozenset({".md", ".txt"})
    calls: int = 0
    error: Exception | None = None
    blocks: tuple[Block, ...] | None = None

    def parse(self, content: bytes, *, filename: str) -> ParsedDocument:
        self.calls += 1
        if self.error is not None:
            raise self.error
        if self.blocks is not None:
            return ParsedDocument(self.blocks, self.name, warnings=("stub-warning",))
        blocks: list[Block] = []
        for raw in content.decode("utf-8").split("\n\n"):
            text = raw.strip()
            if text.startswith("## "):
                blocks.append(Block(BlockKind.HEADING, text[3:], 2))
            elif text.startswith("# "):
                blocks.append(Block(BlockKind.HEADING, text[2:], 1))
            elif text:
                blocks.append(Block(BlockKind.PARAGRAPH, text))
        return ParsedDocument(tuple(blocks), self.name, warnings=("stub-warning",))


class FakeEmbedder:
    """Deterministic 4-dimensional vectors derived from the text."""

    def __init__(self, *, model: str = "fake-embed", dimensions: int = 4) -> None:
        self._model = model
        self._dimensions = dimensions
        self.texts_embedded: list[str] = []
        self.fail: Exception | None = None
        self.wrong_dimensions = False

    @property
    def model(self) -> str:
        return self._model

    @property
    def dimensions(self) -> int:
        return self._dimensions

    def format_document(self, *, title: str, text: str) -> str:
        return f"title: {title} | text: {text}"

    def format_query(self, text: str) -> str:
        return f"query: {text}"

    async def embed(self, texts: Sequence[str]) -> list[list[float]]:
        if self.fail is not None:
            raise self.fail
        self.texts_embedded.extend(texts)
        size = self._dimensions + (1 if self.wrong_dimensions else 0)
        return [[b / 255 for b in hashlib.sha256(text.encode()).digest()[:size]] for text in texts]


class FakeCache:
    def __init__(self) -> None:
        self.data: dict[tuple[str, str], list[float]] = {}

    async def get_many(self, model: str, input_hashes: Sequence[str]) -> dict[str, list[float]]:
        return {h: self.data[(model, h)] for h in input_hashes if (model, h) in self.data}

    async def put_many(self, model: str, vectors: Mapping[str, Sequence[float]]) -> None:
        for text_hash, vector in vectors.items():
            self.data[(model, text_hash)] = list(vector)


class FakeEpoch:
    def __init__(self) -> None:
        self.value = 0

    async def bump(self) -> int:
        self.value += 1
        return self.value

    async def current(self) -> int:
        return self.value


class FakeIndex:
    """Stores items per collection and applies the same access rules as the real filter."""

    def __init__(self) -> None:
        self.collections: dict[str, dict[UUID, IndexedChunk]] = {}
        self.live: str | None = None
        self.leak_everything = False  # simulates a broken filter, to test the second check

    async def live_collection(self) -> str | None:
        return self.live

    async def create_collection(self, profile: IndexProfile) -> str:
        self.collections.setdefault(profile.collection_name, {})
        return profile.collection_name

    async def switch_live(self, collection: str) -> str | None:
        previous, self.live = self.live, collection
        return previous

    async def drop_collection(self, collection: str) -> None:
        self.collections.pop(collection, None)

    async def upsert(self, items: Sequence[IndexedChunk], *, collection: str | None = None) -> None:
        target = self.collections[collection or self._live()]
        for item in items:
            target[item.chunk.id] = item

    async def set_version_state(
        self, *, version_id: UUID, status: str, effective_from: date, effective_to: date | None
    ) -> None:
        target = self.collections[self._live()]
        for chunk_id, item in list(target.items()):
            if item.chunk.version_id == version_id:
                target[chunk_id] = replace(
                    item, status=status, effective_from=effective_from, effective_to=effective_to
                )

    async def delete_document(self, document_id: UUID) -> None:
        target = self.collections[self._live()]
        for chunk_id in [c for c, i in target.items() if i.document_id == document_id]:
            del target[chunk_id]

    async def search(self, query: SearchQuery) -> list[SearchHit]:
        hits: list[SearchHit] = []
        for item in self.collections[self._live()].values():
            visible = (
                item.status == "active"
                and can_read(item.acl, query.principal)
                and item.effective_from <= query.today
                and (item.effective_to is None or query.today <= item.effective_to)
            )
            if visible or self.leak_everything:
                hits.append(self._hit(item))
        return sorted(hits, key=lambda h: (h.document_key, h.section_path))[: query.limit]

    async def count(self, *, version_id: UUID | None = None) -> int:
        items = self.collections.get(self.live or "", {}).values()
        return sum(1 for i in items if version_id is None or i.chunk.version_id == version_id)

    def _live(self) -> str:
        assert self.live is not None
        return self.live

    @staticmethod
    def _hit(item: IndexedChunk) -> SearchHit:
        return SearchHit(
            chunk_id=item.chunk.id,
            score=1.0,
            document_key=item.document_key,
            title=item.title,
            version_number=item.version_number,
            section_path=item.chunk.section_path,
            page_start=item.chunk.page_start,
            page_end=item.chunk.page_end,
            text=item.chunk.text,
            normalized_text=item.chunk.normalized_text,
            language=item.chunk.language.value,
            acl=item.acl,
            status=item.status,
            effective_from=item.effective_from,
            effective_to=item.effective_to,
        )
