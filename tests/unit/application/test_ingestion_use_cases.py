from collections.abc import Sequence
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from types import TracebackType
from typing import Self
from uuid import UUID

import pytest

from hr_assistant.application.errors import (
    DuplicateContentError,
    UnsupportedFileTypeError,
    VersionNotFoundError,
)
from hr_assistant.application.parser_registry import ParserRegistry
from hr_assistant.application.use_cases.process_document_version import ProcessDocumentVersion
from hr_assistant.application.use_cases.register_document_version import (
    RegisterDocumentCommand,
    RegisterDocumentVersion,
    RegistrationOutcome,
)
from hr_assistant.domain.documents import (
    Block,
    BlockKind,
    Chunk,
    ChunkingConfig,
    DocType,
    Document,
    DocumentMetadata,
    DocumentVersion,
    ParsedDocument,
    VersionStatus,
)

NOW = datetime(2026, 11, 17, 9, 0, tzinfo=UTC)
METADATA = DocumentMetadata(title="Leave policy", doc_type=DocType.POLICY, department="HR")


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


class FakeDocuments:
    def __init__(self, store: Store) -> None:
        self._s = store

    async def get_by_key(self, document_key: str) -> Document | None:
        return next((d for d in self._s.documents.values() if d.document_key == document_key), None)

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

    async def count_for_version(self, version_id: UUID) -> int:
        return len(self._s.chunks.get(version_id, []))


class FakeUow:
    def __init__(self, store: Store) -> None:
        self.documents = FakeDocuments(store)
        self.chunks = FakeChunks(store)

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


@dataclass
class StubParser:
    name: str = "stub"
    extensions: frozenset[str] = frozenset({".md", ".txt"})
    calls: int = 0
    error: Exception | None = None
    blocks: tuple[Block, ...] = (
        Block(BlockKind.HEADING, "Leave", 1),
        Block(BlockKind.PARAGRAPH, "Employees receive twenty six days of annual leave."),
    )

    def parse(self, content: bytes, *, filename: str) -> ParsedDocument:
        self.calls += 1
        if self.error is not None:
            raise self.error
        return ParsedDocument(self.blocks, self.name, warnings=("stub-warning",))


@dataclass
class World:
    store: Store
    parser: StubParser
    register: RegisterDocumentVersion
    process: ProcessDocumentVersion


def make_world() -> World:
    store = Store()
    parser = StubParser()
    registry = ParserRegistry([parser])

    def uow_factory() -> FakeUow:
        return FakeUow(store)

    return World(
        store=store,
        parser=parser,
        register=RegisterDocumentVersion(
            uow_factory=uow_factory,
            blob_store=FakeBlobStore(store),
            parsers=registry,
            job_queue=FakeQueue(store),
            clock=FixedClock(),
        ),
        process=ProcessDocumentVersion(
            uow_factory=uow_factory,
            blob_store=FakeBlobStore(store),
            parsers=registry,
            clock=FixedClock(),
            chunking=ChunkingConfig(),
        ),
    )


def command(
    content: bytes = b"# Leave\n\nv1", key: str = "leave-policy", name: str = "leave.md"
) -> RegisterDocumentCommand:
    return RegisterDocumentCommand(key, name, content, METADATA)


async def test_register_creates_a_pending_version_and_queues_a_job() -> None:
    world = make_world()

    result = await world.register.execute(command())

    assert result.outcome is RegistrationOutcome.CREATED
    assert result.version_number == 1
    assert result.status is VersionStatus.PENDING
    assert world.store.queued == [result.version_id]
    assert len(world.store.blobs) == 1


async def test_registering_identical_content_again_changes_nothing() -> None:
    world = make_world()
    first = await world.register.execute(command())

    again = await world.register.execute(command())

    assert again.outcome is RegistrationOutcome.UNCHANGED
    assert again.version_id == first.version_id
    assert len(world.store.versions) == 1
    assert len(world.store.queued) == 1


async def test_changed_content_creates_the_next_version() -> None:
    world = make_world()
    await world.register.execute(command(b"first"))

    second = await world.register.execute(command(b"second"))

    assert second.version_number == 2
    assert len(world.store.versions) == 2


async def test_same_content_under_another_key_is_rejected() -> None:
    world = make_world()
    await world.register.execute(command(b"same bytes", key="leave-policy"))

    with pytest.raises(DuplicateContentError, match="leave-policy"):
        await world.register.execute(command(b"same bytes", key="other-policy"))


async def test_unsupported_extension_is_rejected() -> None:
    world = make_world()

    with pytest.raises(UnsupportedFileTypeError):
        await world.register.execute(command(name="malware.exe"))


async def test_invalid_key_and_empty_file_are_rejected() -> None:
    world = make_world()

    with pytest.raises(ValueError, match="slug"):
        await world.register.execute(command(key="Bad Key!"))
    with pytest.raises(ValueError, match="empty"):
        await world.register.execute(command(content=b""))


async def test_enqueue_can_be_disabled_for_inline_processing() -> None:
    world = make_world()

    await world.register.execute(command(), enqueue=False)

    assert world.store.queued == []


async def test_processing_stores_chunks_and_marks_the_version_chunked() -> None:
    world = make_world()
    registered = await world.register.execute(command())

    result = await world.process.execute(registered.version_id)

    version = world.store.versions[registered.version_id]
    assert result.status is VersionStatus.CHUNKED
    assert version.status is VersionStatus.CHUNKED
    assert version.chunk_count == len(world.store.chunks[registered.version_id]) >= 1
    assert version.parser_name == "stub"
    assert version.normalizer_version
    assert version.chunker_version
    assert version.warnings == ("stub-warning",)
    assert world.store.chunks[registered.version_id][0].section_path == ("Leave",)


async def test_processing_twice_does_not_parse_twice() -> None:
    world = make_world()
    registered = await world.register.execute(command())
    await world.process.execute(registered.version_id)

    again = await world.process.execute(registered.version_id)

    assert again.status is VersionStatus.CHUNKED
    assert world.parser.calls == 1


async def test_parse_errors_are_recorded_not_raised() -> None:
    world = make_world()
    world.parser.error = ValueError("corrupt file")
    registered = await world.register.execute(command())

    result = await world.process.execute(registered.version_id)

    version = world.store.versions[registered.version_id]
    assert result.status is VersionStatus.FAILED
    assert version.status is VersionStatus.FAILED
    assert version.error == "ValueError: corrupt file"
    assert registered.version_id not in world.store.chunks


async def test_document_without_text_fails_with_a_clear_error() -> None:
    world = make_world()
    world.parser.blocks = ()
    registered = await world.register.execute(command())

    result = await world.process.execute(registered.version_id)

    assert result.status is VersionStatus.FAILED
    assert result.error is not None
    assert result.error.startswith("EmptyDocumentError")


async def test_failed_version_can_be_reprocessed() -> None:
    world = make_world()
    world.parser.error = ValueError("temporary")
    registered = await world.register.execute(command())
    await world.process.execute(registered.version_id)

    world.parser.error = None
    result = await world.process.execute(registered.version_id)

    assert result.status is VersionStatus.CHUNKED


async def test_version_stuck_in_processing_is_reprocessed() -> None:
    world = make_world()
    registered = await world.register.execute(command())
    stuck = replace(world.store.versions[registered.version_id], status=VersionStatus.PROCESSING)
    world.store.versions[registered.version_id] = stuck

    result = await world.process.execute(registered.version_id)

    assert result.status is VersionStatus.CHUNKED


async def test_unknown_version_raises() -> None:
    world = make_world()

    with pytest.raises(VersionNotFoundError):
        await world.process.execute(UUID(int=1))
