from collections.abc import Mapping, Sequence
from typing import Protocol


class EmbeddingCache(Protocol):
    """Persistent cache of document embeddings keyed by (model, SHA-256 of the embedded text)."""

    async def get_many(self, model: str, input_hashes: Sequence[str]) -> dict[str, list[float]]: ...

    async def put_many(self, model: str, vectors: Mapping[str, Sequence[float]]) -> None: ...
