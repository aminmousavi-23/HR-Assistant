"""Operational health model used by the readiness use case and its probes."""

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum


class HealthStatus(StrEnum):
    UP = "up"
    DOWN = "down"


@dataclass(frozen=True, slots=True)
class ProbeResult:
    """Outcome of checking one dependency (database, vector store, LLM runtime...)."""

    name: str
    status: HealthStatus
    latency_ms: float
    detail: str | None = None


@dataclass(frozen=True, slots=True)
class ReadinessReport:
    """Aggregated readiness. With no probes registered the service is considered UP."""

    checked_at: datetime
    probes: tuple[ProbeResult, ...]

    @property
    def status(self) -> HealthStatus:
        if all(probe.status is HealthStatus.UP for probe in self.probes):
            return HealthStatus.UP
        return HealthStatus.DOWN
