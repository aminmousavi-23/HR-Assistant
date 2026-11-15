import time

from qdrant_client import AsyncQdrantClient

from hr_assistant.application.health import ProbeResult
from hr_assistant.infrastructure.health import probe_up


class QdrantProbe:
    name = "qdrant"

    def __init__(self, client: AsyncQdrantClient) -> None:
        self._client = client

    async def check(self) -> ProbeResult:
        started = time.perf_counter()
        await self._client.get_collections()
        return probe_up(self.name, started)
