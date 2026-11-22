"""Background task handlers. They are plain async functions with no queue-library imports;
`bootstrap/container.py` registers them on the broker. Every handler must be idempotent
because Redis Streams delivery is at-least-once."""

from typing import Any
from uuid import UUID

from taskiq import AsyncBroker

from hr_assistant.application.use_cases.index_document_version import IndexDocumentVersion
from hr_assistant.application.use_cases.process_document_version import ProcessDocumentVersion

PING_TASK = "system.ping"
PROCESS_VERSION_TASK = "ingestion.process_version"
INDEX_VERSION_TASK = "indexing.index_version"


async def ping() -> str:
    """Smoke-test task: proves producer, Redis stream and worker are wired together."""
    return "pong"


def register_tasks(
    broker: AsyncBroker,
    *,
    process_document_version: ProcessDocumentVersion,
    index_document_version: IndexDocumentVersion,
) -> dict[str, Any]:
    """Register all handlers and return the task handles by name."""

    async def process_version(version_id: str) -> str:
        result = await process_document_version.execute(UUID(version_id))
        return result.status.value

    async def index_version(version_id: str) -> str:
        result = await index_document_version.execute(UUID(version_id))
        return result.status.value

    return {
        PING_TASK: broker.register_task(ping, task_name=PING_TASK),
        PROCESS_VERSION_TASK: broker.register_task(process_version, task_name=PROCESS_VERSION_TASK),
        INDEX_VERSION_TASK: broker.register_task(index_version, task_name=INDEX_VERSION_TASK),
    }
