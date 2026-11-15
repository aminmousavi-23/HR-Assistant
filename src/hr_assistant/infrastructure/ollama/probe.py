import time
from collections.abc import Collection, Sequence
from typing import Any

import httpx

from hr_assistant.application.health import ProbeResult
from hr_assistant.infrastructure.health import probe_down, probe_up


def is_model_available(wanted: str, available: Collection[str]) -> bool:
    if ":" in wanted:
        return wanted in available
    return wanted in available or f"{wanted}:latest" in available


class OllamaProbe:
    """Readiness probe: Ollama is reachable AND the configured models are pulled.

    Failing fast on a missing model avoids confusing errors on the first real request.
    """

    name = "ollama"

    def __init__(self, client: httpx.AsyncClient, required_models: Sequence[str]) -> None:
        self._client = client
        self._required_models = tuple(required_models)

    async def check(self) -> ProbeResult:
        started = time.perf_counter()
        response = await self._client.get("/api/tags")
        response.raise_for_status()
        payload: Any = response.json()
        models: list[Any] = payload.get("models", [])
        available = {str(m["name"]) for m in models if isinstance(m, dict) and "name" in m}
        missing = [m for m in self._required_models if not is_model_available(m, available)]
        if missing:
            return probe_down(self.name, started, "missing models: " + ", ".join(missing))
        return probe_up(self.name, started)
