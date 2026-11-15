import asyncio
from dataclasses import dataclass
from datetime import UTC, datetime

from hr_assistant.application.health import HealthStatus, ProbeResult
from hr_assistant.application.use_cases.check_readiness import CheckReadiness

NOW = datetime(2026, 11, 15, 12, 0, tzinfo=UTC)


class FixedClock:
    def now(self) -> datetime:
        return NOW


@dataclass
class FakeProbe:
    name: str
    status: HealthStatus = HealthStatus.UP
    delay_s: float = 0.0
    error: Exception | None = None

    async def check(self) -> ProbeResult:
        if self.delay_s:
            await asyncio.sleep(self.delay_s)
        if self.error is not None:
            raise self.error
        return ProbeResult(name=self.name, status=self.status, latency_ms=0.0)


def make_use_case(*probes: FakeProbe, timeout_s: float = 1.0) -> CheckReadiness:
    return CheckReadiness(probes=probes, clock=FixedClock(), probe_timeout_s=timeout_s)


async def test_no_probes_is_up() -> None:
    report = await make_use_case().execute()

    assert report.status is HealthStatus.UP
    assert report.probes == ()
    assert report.checked_at == NOW


async def test_all_probes_up_is_up() -> None:
    report = await make_use_case(FakeProbe("db"), FakeProbe("qdrant")).execute()

    assert report.status is HealthStatus.UP
    assert [p.name for p in report.probes] == ["db", "qdrant"]


async def test_one_probe_down_makes_report_down() -> None:
    report = await make_use_case(FakeProbe("db"), FakeProbe("qdrant", HealthStatus.DOWN)).execute()

    assert report.status is HealthStatus.DOWN


async def test_raising_probe_is_down_and_message_is_not_leaked() -> None:
    probe = FakeProbe("db", error=RuntimeError("password=secret-value"))

    report = await make_use_case(probe).execute()

    (result,) = report.probes
    assert result.status is HealthStatus.DOWN
    assert result.detail == "RuntimeError"
    assert "secret" not in (result.detail or "")


async def test_slow_probe_times_out() -> None:
    report = await make_use_case(FakeProbe("ollama", delay_s=0.5), timeout_s=0.01).execute()

    (result,) = report.probes
    assert result.status is HealthStatus.DOWN
    assert result.detail is not None
    assert result.detail.startswith("timed out")
