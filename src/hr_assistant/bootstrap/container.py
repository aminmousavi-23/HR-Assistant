from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

from taskiq import AsyncBroker

from hr_assistant.application.parser_registry import ParserRegistry
from hr_assistant.application.ports.clock import Clock
from hr_assistant.application.ports.health import HealthProbe
from hr_assistant.application.use_cases.check_readiness import CheckReadiness
from hr_assistant.application.use_cases.process_document_version import ProcessDocumentVersion
from hr_assistant.application.use_cases.register_document_version import RegisterDocumentVersion
from hr_assistant.config.settings import Settings
from hr_assistant.domain.documents import ChunkingConfig
from hr_assistant.infrastructure.clock import SystemClock
from hr_assistant.infrastructure.ollama.client import create_ollama_http_client
from hr_assistant.infrastructure.ollama.probe import OllamaProbe
from hr_assistant.infrastructure.parsers.docx import DocxParser
from hr_assistant.infrastructure.parsers.html import HtmlParser
from hr_assistant.infrastructure.parsers.markdown import MarkdownParser
from hr_assistant.infrastructure.parsers.pdf import PdfParser
from hr_assistant.infrastructure.parsers.text import TextParser
from hr_assistant.infrastructure.postgres.engine import build_database_url, create_engine
from hr_assistant.infrastructure.postgres.probe import PostgresProbe
from hr_assistant.infrastructure.postgres.repositories import SqlUnitOfWork, create_session_factory
from hr_assistant.infrastructure.qdrant.client import create_qdrant_client
from hr_assistant.infrastructure.qdrant.probe import QdrantProbe
from hr_assistant.infrastructure.queue.broker import build_broker
from hr_assistant.infrastructure.queue.job_queue import TaskiqJobQueue
from hr_assistant.infrastructure.redis.client import create_redis_client
from hr_assistant.infrastructure.redis.probe import RedisProbe
from hr_assistant.infrastructure.storage.local_blob_store import LocalBlobStore
from hr_assistant.interface.worker.tasks import PROCESS_VERSION_TASK, register_tasks


@dataclass(frozen=True, slots=True)
class Container:
    """Holds the fully wired object graph. New adapters and use cases are added here."""

    settings: Settings
    clock: Clock
    check_readiness: CheckReadiness
    register_document_version: RegisterDocumentVersion
    process_document_version: ProcessDocumentVersion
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
    qdrant_client = create_qdrant_client(settings.qdrant_url)
    ollama_http = create_ollama_http_client(settings.ollama_base_url)

    probes: list[HealthProbe] = [
        PostgresProbe(engine),
        RedisProbe(redis_client),
        QdrantProbe(qdrant_client),
        OllamaProbe(ollama_http, [settings.ollama_embedding_model, settings.ollama_chat_model]),
    ]

    # Ingestion
    session_factory = create_session_factory(engine)

    def uow_factory() -> SqlUnitOfWork:
        return SqlUnitOfWork(session_factory)

    blob_store = LocalBlobStore(settings.blob_store_path)
    parsers = ParserRegistry(
        [TextParser(), MarkdownParser(), HtmlParser(), DocxParser(), PdfParser()]
    )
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
    )

    broker = build_broker(redis_url=settings.redis_url.get_secret_value())
    tasks = register_tasks(broker, process_document_version=process_document_version)
    register_document_version = RegisterDocumentVersion(
        uow_factory=uow_factory,
        blob_store=blob_store,
        parsers=parsers,
        job_queue=TaskiqJobQueue(tasks[PROCESS_VERSION_TASK]),
        clock=clock,
    )

    return Container(
        settings=settings,
        clock=clock,
        check_readiness=CheckReadiness(probes=probes, clock=clock),
        register_document_version=register_document_version,
        process_document_version=process_document_version,
        broker=broker,
        tasks=tasks,
        shutdown_callbacks=(
            engine.dispose,
            redis_client.aclose,
            qdrant_client.close,
            ollama_http.aclose,
        ),
    )
