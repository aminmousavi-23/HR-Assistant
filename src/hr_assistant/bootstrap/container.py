from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from hr_assistant.application.ports.clock import Clock
from hr_assistant.application.ports.health import HealthProbe
from hr_assistant.application.use_cases.check_readiness import CheckReadiness
from hr_assistant.config.settings import Settings
from hr_assistant.infrastructure.clock import SystemClock
from hr_assistant.infrastructure.ollama.client import create_ollama_http_client
from hr_assistant.infrastructure.ollama.probe import OllamaProbe
from hr_assistant.infrastructure.postgres.engine import (
    build_database_url,
    create_engine,
)
from hr_assistant.infrastructure.postgres.probe import PostgresProbe
from hr_assistant.infrastructure.qdrant.client import create_qdrant_client
from hr_assistant.infrastructure.qdrant.probe import QdrantProbe
from hr_assistant.infrastructure.redis.client import create_redis_client
from hr_assistant.infrastructure.redis.probe import RedisProbe


@dataclass(frozen=True, slots=True)
class Container:
    """Holds the fully wired object graph. New adapters and use cases are added here."""

    settings: Settings
    clock: Clock
    check_readiness: CheckReadiness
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
    return Container(
        settings=settings,
        clock=clock,
        check_readiness=CheckReadiness(probes=probes, clock=clock),
        shutdown_callbacks=(
            engine.dispose,
            redis_client.aclose,
            qdrant_client.close,
            ollama_http.aclose,
        ),
    )
