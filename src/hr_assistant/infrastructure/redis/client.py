from redis.asyncio import Redis


def create_redis_client(url: str) -> Redis:
    """Create an async Redis client. It connects lazily on first use."""
    return Redis.from_url(url, decode_responses=True, socket_connect_timeout=2.0)
