from redis.asyncio import Redis

EPOCH_KEY = "hr:content_epoch"


class RedisContentEpoch:
    """Counter stored in Redis. It has no TTL on purpose: with the `volatile-lru` policy only keys
    that expire can be evicted, so the epoch is never lost (ADR-017)."""

    def __init__(self, client: Redis) -> None:
        self._client = client

    async def bump(self) -> int:
        return int(await self._client.incr(EPOCH_KEY))

    async def current(self) -> int:
        value = await self._client.get(EPOCH_KEY)
        return int(value) if value else 0
