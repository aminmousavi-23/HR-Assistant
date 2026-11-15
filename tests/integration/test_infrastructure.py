"""Tests against the real local infrastructure.

Prerequisites: `uv run poe infra-up`, `uv run poe db-upgrade`, and Ollama running with the
configured models pulled. Each test is skipped automatically when its service is not reachable.
"""

import socket
from pathlib import Path
from urllib.parse import urlparse

import pytest
from sqlalchemy import text

from hr_assistant.application.health import HealthStatus
from hr_assistant.config.settings import Settings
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

pytestmark = pytest.mark.integration

REPO_ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def infra_settings() -> Settings:
    # The autouse fixture hides the developer's .env from other tests; read it explicitly here.
    return Settings(_env_file=REPO_ROOT / ".env")


def _require_service(host: str | None, port: int | None, name: str) -> None:
    try:
        with socket.create_connection((host or "127.0.0.1", port or 80), timeout=0.5):
            return
    except OSError:
        pytest.skip(f"{name} is not reachable (run `uv run poe infra-up`)")


def _require_url(url: str, name: str) -> None:
    parsed = urlparse(url)
    _require_service(parsed.hostname, parsed.port, name)


async def test_postgres_probe_is_up(infra_settings: Settings) -> None:
    _require_service(infra_settings.postgres_host, infra_settings.postgres_port, "postgres")
    engine = create_engine(
        build_database_url(
            host=infra_settings.postgres_host,
            port=infra_settings.postgres_port,
            user=infra_settings.postgres_user,
            password=infra_settings.postgres_password.get_secret_value(),
            database=infra_settings.postgres_db,
        )
    )
    try:
        result = await PostgresProbe(engine).check()
        async with engine.connect() as connection:
            rows = await connection.execute(
                text(
                    "SELECT table_name FROM information_schema.tables WHERE table_schema = 'public'"
                )
            )
            tables = {row[0] for row in rows}
    finally:
        await engine.dispose()

    assert result.status is HealthStatus.UP
    # Requires `uv run poe db-upgrade` to have been run once.
    assert {"departments", "users", "audit_events", "alembic_version"} <= tables


async def test_redis_probe_is_up(infra_settings: Settings) -> None:
    url = infra_settings.redis_url.get_secret_value()
    _require_url(url, "redis")
    client = create_redis_client(url)
    try:
        result = await RedisProbe(client).check()
    finally:
        await client.aclose()

    assert result.status is HealthStatus.UP


async def test_qdrant_probe_is_up(infra_settings: Settings) -> None:
    _require_url(infra_settings.qdrant_url, "qdrant")
    client = create_qdrant_client(infra_settings.qdrant_url)
    try:
        result = await QdrantProbe(client).check()
    finally:
        await client.close()

    assert result.status is HealthStatus.UP


async def test_ollama_probe_reports_configured_models(infra_settings: Settings) -> None:
    _require_url(infra_settings.ollama_base_url, "ollama")
    client = create_ollama_http_client(infra_settings.ollama_base_url)
    probe = OllamaProbe(
        client,
        [infra_settings.ollama_embedding_model, infra_settings.ollama_chat_model],
    )
    try:
        result = await probe.check()
    finally:
        await client.aclose()

    # A DOWN result names the missing models: run `ollama pull <model>` for each one.
    assert result.status is HealthStatus.UP, result.detail
