"""Small helpers shared by every health probe adapter."""

import time

from hr_assistant.application.health import HealthStatus, ProbeResult


def probe_up(name: str, started: float) -> ProbeResult:
    """`started` is a `time.perf_counter()` value taken before the check began."""
    return ProbeResult(
        name=name,
        status=HealthStatus.UP,
        latency_ms=(time.perf_counter() - started) * 1000,
    )


def probe_down(name: str, started: float, detail: str) -> ProbeResult:
    return ProbeResult(
        name=name,
        status=HealthStatus.DOWN,
        latency_ms=(time.perf_counter() - started) * 1000,
        detail=detail,
    )
