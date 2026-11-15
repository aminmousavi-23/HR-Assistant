import time

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from hr_assistant.application.health import ProbeResult
from hr_assistant.infrastructure.health import probe_up


class PostgresProbe:
    """Readiness probe: can we open a connection and run a trivial query?"""

    name = "postgres"

    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    async def check(self) -> ProbeResult:
        started = time.perf_counter()
        async with self._engine.connect() as connection:
            await connection.execute(text("SELECT 1"))
        return probe_up(self.name, started)
