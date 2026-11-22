from collections.abc import Sequence
from typing import Protocol


class Embedder(Protocol):
    """Turns text into dense vectors. Model-specific prefixes live in the adapter (ADR-008)."""

    @property
    def model(self) -> str: ...

    @property
    def dimensions(self) -> int: ...

    def format_document(self, *, title: str, text: str) -> str:
        """The exact string that is embedded for a chunk (also the embedding-cache key)."""
        ...

    def format_query(self, text: str) -> str: ...

    async def embed(self, texts: Sequence[str]) -> list[list[float]]:
        """Embed already formatted strings. Must raise instead of silently truncating."""
        ...
