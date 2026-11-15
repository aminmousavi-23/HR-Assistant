import time

from redis.asyncio import Redis

from hr_assistant.application.health import ProbeResult
from hr_assistant.infrastructure.health import probe_up


class RedisProbe:
    name = "redis"

    def __init__(self, client: Redis) -> None:
        self._client = client

    async def check(self) -> ProbeResult:
        started = time.perf_counter()
        await self._client.ping()
        return probe_up(self.name, started)
