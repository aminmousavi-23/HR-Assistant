from typing import Protocol

from hr_assistant.application.health import ProbeResult


class HealthProbe(Protocol):
    """Checks one external dependency. Adapters for Postgres, Qdrant, Redis and Ollama
    implement this in Step 3 and later."""

    @property
    def name(self) -> str: ...

    async def check(self) -> ProbeResult: ...
