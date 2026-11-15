"""Queue smoke test: sends `system.ping` and waits for the worker's answer.

Needs Redis (`uv run poe infra-up`) and a running worker (`uv run poe worker`), then:
    uv run poe smoke-queue
"""

import asyncio

import structlog

from hr_assistant.bootstrap.worker import broker, tasks


async def main() -> int:
    logger = structlog.get_logger(__name__)
    await broker.startup()
    try:
        handle = await tasks["system.ping"].kiq()
        result = await handle.wait_result(timeout=15)
    finally:
        await broker.shutdown()
    logger.info("queue.smoke", is_err=result.is_err, return_value=result.return_value)
    return 1 if result.is_err else 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
