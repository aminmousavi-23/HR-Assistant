from typing import Any
from uuid import UUID


class TaskiqJobQueue:
    """Adapter for the `JobQueue` port. Needs `broker.startup()` to have been called in this
    process (the API lifespan or CLI does that) before the first enqueue."""

    def __init__(self, process_version_task: Any) -> None:
        self._process_version_task = process_version_task

    async def enqueue_process_version(self, version_id: UUID) -> None:
        await self._process_version_task.kiq(version_id=str(version_id))
