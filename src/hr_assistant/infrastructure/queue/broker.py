from typing import Any

from taskiq import AsyncBroker
from taskiq_redis import RedisAsyncResultBackend, RedisStreamBroker


def build_broker(
    *,
    redis_url: str,
    queue_name: str = "hr-assistant",
    result_ttl_s: int = 3600,
) -> AsyncBroker:
    """Create the Taskiq broker on Redis Streams.

    Stream brokers acknowledge messages, so a job whose worker crashed is delivered again
    (at-least-once). Job handlers MUST therefore be idempotent. Results expire after
    `result_ttl_s` seconds, so every key written here has a TTL (see ADR-017).
    """
    # Task return types are heterogeneous, so the backend is deliberately typed with Any.
    result_backend: RedisAsyncResultBackend[Any] = RedisAsyncResultBackend(
        redis_url=redis_url,
        result_ex_time=result_ttl_s,
    )
    return RedisStreamBroker(url=redis_url, queue_name=queue_name).with_result_backend(
        result_backend
    )
