from enum import StrEnum
from functools import lru_cache
from pathlib import Path
from typing import Literal, Self

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]


class Environment(StrEnum):
    LOCAL = "local"
    TEST = "test"
    STAGING = "staging"
    PRODUCTION = "production"


class LogFormat(StrEnum):
    CONSOLE = "console"  # human-friendly, for local development
    JSON = "json"  # one JSON object per line, for containers and log shippers


class Settings(BaseSettings):
    """Application settings. Every field maps to an `HR_<NAME>` environment variable.

    Hosts default to 127.0.0.1 (not `localhost`): on Windows `localhost` may resolve to IPv6
    first, which adds a connection delay when the service only listens on IPv4.
    """

    model_config = SettingsConfigDict(
        env_prefix="HR_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        frozen=True,
    )

    environment: Environment = Environment.LOCAL
    service_name: str = "hr-assistant"
    log_level: LogLevel = "INFO"
    log_format: LogFormat = LogFormat.CONSOLE

    # PostgreSQL (the same HR_POSTGRES_* variables are read by docker-compose.yml)
    postgres_host: str = "127.0.0.1"
    postgres_port: int = Field(default=5432, ge=1, le=65535)
    postgres_user: str = "hr"
    postgres_password: SecretStr = SecretStr("")
    postgres_db: str = "hr_assistant"

    # Redis (cache, rate limiting, job broker) and Qdrant (vector store)
    redis_url: SecretStr = SecretStr("redis://127.0.0.1:6379/0")
    qdrant_url: str = "http://127.0.0.1:6333"

    # Ollama runs on the host (not in Docker) during development
    ollama_base_url: str = "http://127.0.0.1:11434"
    ollama_embedding_model: str = "embeddinggemma"
    ollama_chat_model: str = "gemma3:4b"
    ollama_embedding_dimensions: int = Field(default=768, ge=8)
    ollama_embedding_context: int = Field(default=2048, ge=128)
    ollama_keep_alive: str = "10m"

    # Indexing
    qdrant_live_alias: str = "hr_chunks_live"
    index_embedding_batch_size: int = Field(default=8, ge=1)
    sparse_avg_length: float = Field(default=120.0, gt=0)

    # Ingestion: raw uploaded files and chunk sizes (in words; see `calibrate_tokens`)
    blob_store_path: Path = Path("data/blobs")
    chunk_target_words: int = Field(default=200, ge=20)
    chunk_max_words: int = Field(default=300, ge=20)
    chunk_overlap_words: int = Field(default=30, ge=0)
    chunk_min_words: int = Field(default=30, ge=1)

    @field_validator("log_level", mode="before")
    @classmethod
    def normalize_log_level(cls, value: object) -> object:
        return value.upper() if isinstance(value, str) else value

    @model_validator(mode="after")
    def require_database_password_outside_local(self) -> Self:
        shared_environment = self.environment in (Environment.STAGING, Environment.PRODUCTION)
        if shared_environment and not self.postgres_password.get_secret_value():
            msg = "HR_POSTGRES_PASSWORD must be set in staging and production"
            raise ValueError(msg)
        return self


@lru_cache
def get_settings() -> Settings:
    """Process-wide settings instance (cached). Tests call `get_settings.cache_clear()`."""
    return Settings()
