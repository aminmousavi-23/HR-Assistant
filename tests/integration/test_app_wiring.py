from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from hr_assistant.bootstrap.asgi import create_application
from hr_assistant.config.settings import get_settings

pytestmark = pytest.mark.integration


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    monkeypatch.setenv("HR_ENVIRONMENT", "test")
    monkeypatch.setenv("HR_LOG_FORMAT", "json")
    get_settings.cache_clear()
    yield TestClient(create_application())
    get_settings.cache_clear()


def test_composition_root_builds_a_working_app(client: TestClient) -> None:
    assert client.get("/health/live").status_code == 200
    assert client.get("/health/ready").status_code == 200


def test_openapi_schema_is_served(client: TestClient) -> None:
    response = client.get("/openapi.json")

    assert response.status_code == 200
    assert "/health/ready" in response.json()["paths"]
