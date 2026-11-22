from array import array
from collections.abc import Mapping, Sequence

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from hr_assistant.infrastructure.postgres.document_models import EmbeddingCacheModel

_BATCH = 100


def pack_vector(vector: Sequence[float]) -> bytes:
    """float32 little-endian bytes: 3 KB for a 768-dimensional vector."""
    return array("f", vector).tobytes()


def unpack_vector(blob: bytes) -> list[float]:
    values = array("f")
    values.frombytes(blob)
    return list(values)


class PgEmbeddingCache:
    """Adapter for the `EmbeddingCache` port. It uses its own short transactions, independent of
    the ingestion unit of work, so a rolled-back ingestion keeps the embeddings it paid for."""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory

    async def get_many(self, model: str, input_hashes: Sequence[str]) -> dict[str, list[float]]:
        found: dict[str, list[float]] = {}
        async with self._session_factory() as session:
            for start in range(0, len(input_hashes), 500):
                result = await session.execute(
                    select(EmbeddingCacheModel.input_hash, EmbeddingCacheModel.vector).where(
                        EmbeddingCacheModel.model == model,
                        EmbeddingCacheModel.input_hash.in_(input_hashes[start : start + 500]),
                    )
                )
                for input_hash, blob in result.all():
                    found[input_hash] = unpack_vector(blob)
        return found

    async def put_many(self, model: str, vectors: Mapping[str, Sequence[float]]) -> None:
        rows = [
            {
                "model": model,
                "input_hash": input_hash,
                "dimensions": len(vector),
                "vector": pack_vector(vector),
            }
            for input_hash, vector in vectors.items()
        ]
        async with self._session_factory() as session:
            for start in range(0, len(rows), _BATCH):
                statement = insert(EmbeddingCacheModel).values(rows[start : start + _BATCH])
                await session.execute(statement.on_conflict_do_nothing())
            await session.commit()
