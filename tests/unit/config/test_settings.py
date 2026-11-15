from pathlib import Path

import pytest
from pydantic import ValidationError

from hr_assistant.config.settings import Environment, LogFormat, Settings, get_settings


def test_defaults() -> None:
    settings = Settings()

    assert settings.environment is Environment.LOCAL
    assert settings.service_name == "hr-assistant"
    assert settings.log_level == "INFO"
    assert settings.log_format is LogFormat.CONSOLE


def test_environment_variables_override_defaults(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HR_ENVIRONMENT", "production")
    monkeypatch.setenv("HR_LOG_FORMAT", "json")

    settings = Settings()

    assert settings.environment is Environment.PRODUCTION
    assert settings.log_format is LogFormat.JSON


def test_log_level_is_case_insensitive(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HR_LOG_LEVEL", "debug")

    assert Settings().log_level == "DEBUG"


def test_invalid_log_level_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HR_LOG_LEVEL", "verbose")

    with pytest.raises(ValidationError):
        Settings()


def test_dotenv_file_is_read_from_working_directory() -> None:
    # conftest already moved the working directory to a fresh tmp dir.
    Path(".env").write_text("HR_SERVICE_NAME=from-dotenv\n", encoding="utf-8")

    assert Settings().service_name == "from-dotenv"


def test_get_settings_is_cached() -> None:
    get_settings.cache_clear()

    assert get_settings() is get_settings()
    get_settings.cache_clear()
