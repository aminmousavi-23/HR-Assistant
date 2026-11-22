from collections.abc import Mapping
from typing import Any
from uuid import UUID


class TaskiqJobQueue:
    """Adapter for the `JobQueue` port. Needs `broker.startup()` to have been called in this
    process (the API lifespan or CLI does that) before the first enqueue.

    `tasks` is the mapping of registered task handles; it is looked up at call time because the
    tasks are registered after the use cases that enqueue them are built."""

    PROCESS_TASK = "ingestion.process_version"
    INDEX_TASK = "indexing.index_version"

    def __init__(self, tasks: Mapping[str, Any]) -> None:
        self._tasks = tasks

    async def enqueue_process_version(self, version_id: UUID) -> None:
        await self._tasks[self.PROCESS_TASK].kiq(version_id=str(version_id))

    async def enqueue_index_version(self, version_id: UUID) -> None:
        await self._tasks[self.INDEX_TASK].kiq(version_id=str(version_id))
