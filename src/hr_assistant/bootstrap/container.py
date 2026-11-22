from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

from qdrant_client import AsyncQdrantClient
from taskiq import AsyncBroker

from hr_assistant.application.chunk_index_builder import ChunkIndexBuilder
from hr_assistant.application.parser_registry import ParserRegistry
from hr_assistant.application.ports.clock import Clock
from hr_assistant.application.ports.health import HealthProbe
from hr_assistant.application.ports.repositories import UnitOfWork
from hr_assistant.application.use_cases.check_readiness import CheckReadiness
from hr_assistant.application.use_cases.delete_document import DeleteDocument
from hr_assistant.application.use_cases.index_document_version import IndexDocumentVersion
from hr_assistant.application.use_cases.process_document_version import ProcessDocumentVersion
from hr_assistant.application.use_cases.register_document_version import RegisterDocumentVersion
from hr_assistant.application.use_cases.reindex_corpus import ReindexCorpus
from hr_assistant.application.use_cases.search_chunks import SearchChunks
from hr_assistant.config.settings import Settings
from hr_assistant.domain.documents import ChunkingConfig
from hr_assistant.domain.indexing import IndexProfile
from hr_assistant.domain.text import NORMALIZER_VERSION, TOKENIZER_VERSION
from hr_assistant.infrastructure.clock import SystemClock
from hr_assistant.infrastructure.ollama.client import (
    create_ollama_embedding_client,
    create_ollama_http_client,
)
from hr_assistant.infrastructure.ollama.embedder import OllamaEmbedder
from hr_assistant.infrastructure.ollama.probe import OllamaProbe
from hr_assistant.infrastructure.parsers.docx import DocxParser
from hr_assistant.infrastructure.parsers.html import HtmlParser
from hr_assistant.infrastructure.parsers.markdown import MarkdownParser
from hr_assistant.infrastructure.parsers.pdf import PdfParser
from hr_assistant.infrastructure.parsers.text import TextParser
from hr_assistant.infrastructure.postgres.embedding_cache import PgEmbeddingCache
from hr_assistant.infrastructure.postgres.engine import build_database_url, create_engine
from hr_assistant.infrastructure.postgres.probe import PostgresProbe
from hr_assistant.infrastructure.postgres.repositories import SqlUnitOfWork, create_session_factory
from hr_assistant.infrastructure.qdrant.client import create_qdrant_client
from hr_assistant.infrastructure.qdrant.index import QdrantChunkIndex
from hr_assistant.infrastructure.qdrant.probe import QdrantProbe
from hr_assistant.infrastructure.queue.broker import build_broker
from hr_assistant.infrastructure.queue.job_queue import TaskiqJobQueue
from hr_assistant.infrastructure.redis.client import create_redis_client
from hr_assistant.infrastructure.redis.content_epoch import RedisContentEpoch
from hr_assistant.infrastructure.redis.probe import RedisProbe
from hr_assistant.infrastructure.storage.local_blob_store import LocalBlobStore
from hr_assistant.interface.worker.tasks import register_tasks


@dataclass(frozen=True, slots=True)
class Container:
    """Holds the fully wired object graph. New adapters and use cases are added here."""

    settings: Settings
    clock: Clock
    check_readiness: CheckReadiness
    uow_factory: Callable[[], UnitOfWork]
    register_document_version: RegisterDocumentVersion
    process_document_version: ProcessDocumentVersion
    index_document_version: IndexDocumentVersion
    delete_document: DeleteDocument
    reindex_corpus: ReindexCorpus
    search_chunks: SearchChunks
    broker: AsyncBroker
    tasks: dict[str, Any]
    shutdown_callbacks: tuple[Callable[[], Awaitable[None]], ...]


def build_container(settings: Settings) -> Container:
    clock = SystemClock()

    # All clients connect lazily, so building the container never needs the services to be up.
    engine = create_engine(
        build_database_url(
            host=settings.postgres_host,
            port=settings.postgres_port,
            user=settings.postgres_user,
            password=settings.postgres_password.get_secret_value(),
            database=settings.postgres_db,
        )
    )
    redis_client = create_redis_client(settings.redis_url.get_secret_value())
    qdrant_client: AsyncQdrantClient = create_qdrant_client(settings.qdrant_url)
    ollama_http = create_ollama_http_client(settings.ollama_base_url)
    ollama_embed_http = create_ollama_embedding_client(settings.ollama_base_url)

    probes: list[HealthProbe] = [
        PostgresProbe(engine),
        RedisProbe(redis_client),
        QdrantProbe(qdrant_client),
        OllamaProbe(ollama_http, [settings.ollama_embedding_model, settings.ollama_chat_model]),
    ]

    session_factory = create_session_factory(engine)

    def uow_factory() -> SqlUnitOfWork:
        return SqlUnitOfWork(session_factory)

    # Search and indexing
    embedder = OllamaEmbedder(
        ollama_embed_http,
        model=settings.ollama_embedding_model,
        dimensions=settings.ollama_embedding_dimensions,
        context=settings.ollama_embedding_context,
        keep_alive=settings.ollama_keep_alive,
    )
    index = QdrantChunkIndex(qdrant_client, live_alias=settings.qdrant_live_alias)
    epoch = RedisContentEpoch(redis_client)
    profile = IndexProfile(
        embedding_model=settings.ollama_embedding_model,
        dimensions=settings.ollama_embedding_dimensions,
        normalizer_version=NORMALIZER_VERSION,
        tokenizer_version=TOKENIZER_VERSION,
    )
    builder = ChunkIndexBuilder(
        embedder=embedder,
        cache=PgEmbeddingCache(session_factory),
        batch_size=settings.index_embedding_batch_size,
        sparse_avg_length=settings.sparse_avg_length,
    )
    index_document_version = IndexDocumentVersion(
        uow_factory=uow_factory,
        builder=builder,
        index=index,
        epoch=epoch,
        clock=clock,
        profile=profile,
    )

    # Ingestion
    blob_store = LocalBlobStore(settings.blob_store_path)
    parsers = ParserRegistry(
        [TextParser(), MarkdownParser(), HtmlParser(), DocxParser(), PdfParser()]
    )
    tasks: dict[str, Any] = {}  # filled below; the job queue looks tasks up when it is used
    job_queue = TaskiqJobQueue(tasks)
    process_document_version = ProcessDocumentVersion(
        uow_factory=uow_factory,
        blob_store=blob_store,
        parsers=parsers,
        clock=clock,
        chunking=ChunkingConfig(
            target_words=settings.chunk_target_words,
            max_words=settings.chunk_max_words,
            overlap_words=settings.chunk_overlap_words,
            min_words=settings.chunk_min_words,
        ),
        job_queue=job_queue,
    )
    broker = build_broker(redis_url=settings.redis_url.get_secret_value())
    tasks.update(
        register_tasks(
            broker,
            process_document_version=process_document_version,
            index_document_version=index_document_version,
        )
    )

    return Container(
        settings=settings,
        clock=clock,
        check_readiness=CheckReadiness(probes=probes, clock=clock),
        uow_factory=uow_factory,
        register_document_version=RegisterDocumentVersion(
            uow_factory=uow_factory,
            blob_store=blob_store,
            parsers=parsers,
            job_queue=job_queue,
            clock=clock,
        ),
        process_document_version=process_document_version,
        index_document_version=index_document_version,
        delete_document=DeleteDocument(
            uow_factory=uow_factory, index=index, epoch=epoch, clock=clock
        ),
        reindex_corpus=ReindexCorpus(
            uow_factory=uow_factory,
            builder=builder,
            index=index,
            epoch=epoch,
            clock=clock,
            profile=profile,
        ),
        search_chunks=SearchChunks(embedder=embedder, index=index, clock=clock),
        broker=broker,
        tasks=tasks,
        shutdown_callbacks=(
            engine.dispose,
            redis_client.aclose,
            qdrant_client.close,
            ollama_http.aclose,
            ollama_embed_http.aclose,
        ),
    )
