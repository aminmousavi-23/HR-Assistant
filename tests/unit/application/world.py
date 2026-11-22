"""Builds the full set of use cases on top of in-memory fakes."""

from dataclasses import dataclass
from uuid import UUID

from hr_assistant.application.chunk_index_builder import ChunkIndexBuilder
from hr_assistant.application.parser_registry import ParserRegistry
from hr_assistant.application.use_cases.delete_document import DeleteDocument
from hr_assistant.application.use_cases.index_document_version import IndexDocumentVersion
from hr_assistant.application.use_cases.process_document_version import ProcessDocumentVersion
from hr_assistant.application.use_cases.register_document_version import (
    RegisterDocumentCommand,
    RegisterDocumentVersion,
)
from hr_assistant.application.use_cases.reindex_corpus import ReindexCorpus
from hr_assistant.application.use_cases.search_chunks import SearchChunks
from hr_assistant.domain.access import AccessLevel
from hr_assistant.domain.documents import ChunkingConfig, DocType, DocumentMetadata
from hr_assistant.domain.indexing import IndexProfile
from hr_assistant.domain.text import NORMALIZER_VERSION, TOKENIZER_VERSION
from tests.unit.application.fakes import (
    FakeBlobStore,
    FakeCache,
    FakeEmbedder,
    FakeEpoch,
    FakeIndex,
    FakeQueue,
    FakeUow,
    FixedClock,
    Store,
    StubParser,
)

METADATA = DocumentMetadata(title="Leave policy", doc_type=DocType.POLICY, department="HR")


def profile_for(model: str = "fake-embed", dimensions: int = 4) -> IndexProfile:
    return IndexProfile(model, dimensions, NORMALIZER_VERSION, TOKENIZER_VERSION)


@dataclass
class World:
    store: Store
    parser: StubParser
    embedder: FakeEmbedder
    cache: FakeCache
    index: FakeIndex
    epoch: FakeEpoch
    register: RegisterDocumentVersion
    process: ProcessDocumentVersion
    index_version: IndexDocumentVersion
    delete: DeleteDocument
    reindex: ReindexCorpus
    search: SearchChunks
    builder: ChunkIndexBuilder


def make_world(*, profile: IndexProfile | None = None) -> World:
    store = Store()
    parser = StubParser()
    embedder = FakeEmbedder()
    cache = FakeCache()
    index = FakeIndex()
    epoch = FakeEpoch()
    clock = FixedClock()
    registry = ParserRegistry([parser])
    profile = profile or profile_for()
    builder = ChunkIndexBuilder(embedder=embedder, cache=cache, batch_size=2)

    def uow_factory() -> FakeUow:
        return FakeUow(store)

    return World(
        store=store,
        parser=parser,
        embedder=embedder,
        cache=cache,
        index=index,
        epoch=epoch,
        register=RegisterDocumentVersion(
            uow_factory=uow_factory,
            blob_store=FakeBlobStore(store),
            parsers=registry,
            job_queue=FakeQueue(store),
            clock=clock,
        ),
        process=ProcessDocumentVersion(
            uow_factory=uow_factory,
            blob_store=FakeBlobStore(store),
            parsers=registry,
            clock=clock,
            chunking=ChunkingConfig(),
            job_queue=FakeQueue(store),
        ),
        index_version=IndexDocumentVersion(
            uow_factory=uow_factory,
            builder=builder,
            index=index,
            epoch=epoch,
            clock=clock,
            profile=profile,
        ),
        delete=DeleteDocument(uow_factory=uow_factory, index=index, epoch=epoch, clock=clock),
        reindex=ReindexCorpus(
            uow_factory=uow_factory,
            builder=builder,
            index=index,
            epoch=epoch,
            clock=clock,
            profile=profile,
        ),
        search=SearchChunks(embedder=embedder, index=index, clock=clock),
        builder=builder,
    )


def reindex_with(world: World, profile: IndexProfile) -> ReindexCorpus:
    """A reindex use case for another embedding setup, sharing the world's fakes."""
    store = world.store

    def uow_factory() -> FakeUow:
        return FakeUow(store)

    return ReindexCorpus(
        uow_factory=uow_factory,
        builder=world.builder,
        index=world.index,
        epoch=world.epoch,
        clock=FixedClock(),
        profile=profile,
    )


def command(
    content: bytes = b"# Leave\n\nv1",
    key: str = "leave-policy",
    name: str = "leave.md",
    metadata: DocumentMetadata = METADATA,
) -> RegisterDocumentCommand:
    return RegisterDocumentCommand(key, name, content, metadata)


async def ingest(
    world: World,
    content: bytes = b"# Leave\n\nv1",
    *,
    key: str = "leave-policy",
    metadata: DocumentMetadata = METADATA,
) -> UUID:
    """Register and process a document inline; returns the version id (status 'chunked')."""
    registered = await world.register.execute(
        command(content, key, metadata=metadata), enqueue=False
    )
    await world.process.execute(registered.version_id, enqueue_indexing=False)
    return registered.version_id


def restricted(level: AccessLevel, *departments: str) -> DocumentMetadata:
    return DocumentMetadata(
        title="Restricted",
        doc_type=DocType.PROCEDURE,
        department="HR",
        access_level=level,
        allowed_departments=frozenset(departments),
    )
