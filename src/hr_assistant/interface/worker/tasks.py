"""Background task handlers. They are plain async functions with no queue-library imports;
`bootstrap/worker.py` registers them on the broker. Every handler must be idempotent
because Redis Streams delivery is at-least-once."""

from typing import Any

from taskiq import AsyncBroker


async def ping() -> str:
    """Smoke-test task: proves producer, Redis stream and worker are wired together."""
    return "pong"


def register_tasks(broker: AsyncBroker) -> dict[str, Any]:
    """Register all handlers and return the task handles by name (used by the smoke test)."""
    return {
        "system.ping": broker.register_task(ping, task_name="system.ping"),
    }
