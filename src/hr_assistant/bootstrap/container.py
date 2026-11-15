from dataclasses import dataclass

from hr_assistant.application.ports.clock import Clock
from hr_assistant.application.ports.health import HealthProbe
from hr_assistant.application.use_cases.check_readiness import CheckReadiness
from hr_assistant.config.settings import Settings
from hr_assistant.infrastructure.clock import SystemClock


@dataclass(frozen=True, slots=True)
class Container:
    """Holds the fully wired object graph. New adapters and use cases are added here."""

    settings: Settings
    clock: Clock
    check_readiness: CheckReadiness


def build_container(settings: Settings) -> Container:
    clock = SystemClock()
    # Step 3 registers real probes (PostgreSQL, Qdrant, Redis, Ollama) here.
    probes: list[HealthProbe] = []
    return Container(
        settings=settings,
        clock=clock,
        check_readiness=CheckReadiness(probes=probes, clock=clock),
    )
