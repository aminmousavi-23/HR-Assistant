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


def test_readiness_reports_every_infrastructure_probe(client: TestClient) -> None:
    # Works with or without the infrastructure running: 200 when everything is up, 503 otherwise.
    response = client.get("/health/ready")

    assert response.status_code in (200, 503)
    names = {probe["name"] for probe in response.json()["probes"]}
    assert names == {"postgres", "redis", "qdrant", "ollama"}


def test_openapi_schema_is_served(client: TestClient) -> None:
    response = client.get("/openapi.json")

    assert response.status_code == 200
    assert "/health/ready" in response.json()["paths"]
