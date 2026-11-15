from dataclasses import dataclass
from datetime import UTC, datetime

from fastapi.testclient import TestClient

from hr_assistant.application.health import HealthStatus, ProbeResult
from hr_assistant.application.use_cases.check_readiness import CheckReadiness
from hr_assistant.config.settings import Settings
from hr_assistant.interface.api.app import create_app


class FixedClock:
    def now(self) -> datetime:
        return datetime(2026, 11, 15, 12, 0, tzinfo=UTC)


@dataclass
class StaticProbe:
    name: str
    status: HealthStatus

    async def check(self) -> ProbeResult:
        return ProbeResult(name=self.name, status=self.status, latency_ms=1.0)


def make_client(*probes: StaticProbe) -> TestClient:
    use_case = CheckReadiness(probes=probes, clock=FixedClock())
    return TestClient(create_app(settings=Settings(), check_readiness=use_case))


def test_liveness_is_always_up() -> None:
    response = make_client(StaticProbe("db", HealthStatus.DOWN)).get("/health/live")

    assert response.status_code == 200
    assert response.json() == {"status": "up"}


def test_readiness_is_200_when_dependencies_are_up() -> None:
    response = make_client(StaticProbe("db", HealthStatus.UP)).get("/health/ready")

    body = response.json()
    assert response.status_code == 200
    assert body["status"] == "up"
    assert body["probes"][0]["name"] == "db"


def test_readiness_is_503_when_a_dependency_is_down() -> None:
    response = make_client(
        StaticProbe("db", HealthStatus.UP), StaticProbe("qdrant", HealthStatus.DOWN)
    ).get("/health/ready")

    assert response.status_code == 503
    assert response.json()["status"] == "down"


def test_shutdown_callbacks_run_on_exit_even_if_one_fails() -> None:
    calls: list[str] = []

    async def first() -> None:
        calls.append("first")

    async def broken() -> None:
        raise RuntimeError("boom")

    async def last() -> None:
        calls.append("last")

    app = create_app(
        settings=Settings(),
        check_readiness=CheckReadiness(probes=(), clock=FixedClock()),
        shutdown_callbacks=[first, broken, last],
    )

    with TestClient(app):
        pass

    assert calls == ["first", "last"]
