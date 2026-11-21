from typing import Protocol


class BlobStore(Protocol):
    """Stores raw uploaded files. Keys are SHA-256 checksums (content-addressed, so identical
    files are stored once and `put` is idempotent)."""

    async def put(self, key: str, content: bytes) -> None: ...

    async def get(self, key: str) -> bytes: ...
