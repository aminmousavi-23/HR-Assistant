import asyncio
import time
from collections.abc import Sequence

from hr_assistant.application.health import HealthStatus, ProbeResult, ReadinessReport
from hr_assistant.application.ports.clock import Clock
from hr_assistant.application.ports.health import HealthProbe


class CheckReadiness:
    """Runs every registered probe concurrently and aggregates the result.

    A probe that raises or times out is reported as DOWN. Only the exception *type*
    is exposed, never its message, so credentials or hostnames cannot leak through
    the health endpoint.
    """

    def __init__(
        self,
        *,
        probes: Sequence[HealthProbe],
        clock: Clock,
        probe_timeout_s: float = 2.0,
    ) -> None:
        self._probes = tuple(probes)
        self._clock = clock
        self._probe_timeout_s = probe_timeout_s

    async def execute(self) -> ReadinessReport:
        results = await asyncio.gather(*(self._run(probe) for probe in self._probes))
        return ReadinessReport(checked_at=self._clock.now(), probes=tuple(results))

    async def _run(self, probe: HealthProbe) -> ProbeResult:
        started = time.perf_counter()
        try:
            async with asyncio.timeout(self._probe_timeout_s):
                return await probe.check()
        except TimeoutError:
            detail = f"timed out after {self._probe_timeout_s:g}s"
        except Exception as exc:
            detail = type(exc).__name__
        return ProbeResult(
            name=probe.name,
            status=HealthStatus.DOWN,
            latency_ms=(time.perf_counter() - started) * 1000,
            detail=detail,
        )
