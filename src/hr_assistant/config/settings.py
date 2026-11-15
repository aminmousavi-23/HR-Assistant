from enum import StrEnum
from functools import lru_cache
from typing import Literal

from pydantic import field_validator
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
    """Application settings. Every field maps to an `HR_<NAME>` environment variable."""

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

    @field_validator("log_level", mode="before")
    @classmethod
    def normalize_log_level(cls, value: object) -> object:
        return value.upper() if isinstance(value, str) else value


@lru_cache
def get_settings() -> Settings:
    """Process-wide settings instance (cached). Tests call `get_settings.cache_clear()`."""
    return Settings()
