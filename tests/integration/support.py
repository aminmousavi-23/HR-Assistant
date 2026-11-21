import socket
from pathlib import Path

import pytest

from hr_assistant.config.settings import Settings

REPO_ROOT = Path(__file__).resolve().parents[2]


def load_dev_settings() -> Settings:
    """Settings from the developer's real `.env` (the autouse fixture hides it from other tests)."""
    return Settings(_env_file=REPO_ROOT / ".env")


def require_service(host: str, port: int, name: str) -> None:
    """Skip the test when a local service is not running."""
    try:
        with socket.create_connection((host, port), timeout=0.5):
            return
    except OSError:
        pytest.skip(f"{name} is not reachable (run `uv run poe infra-up`)")
