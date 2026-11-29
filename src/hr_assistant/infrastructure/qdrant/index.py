from collections.abc import Sequence
from datetime import date
from uuid import UUID

from qdrant_client import AsyncQdrantClient, models

from hr_assistant.application.ports.chunk_index import (
    IndexedChunk,
    SearchHit,
    SearchMode,
    SearchQuery,
)
from hr_assistant.domain.indexing import IndexProfile
from hr_assistant.infrastructure.qdrant.filters import access_filter, by_field
from hr_assistant.infrastructure.qdrant.payload import (
    INTEGER_FIELDS,
    KEYWORD_FIELDS,
    date_to_ordinal,
    hit_from_payload,
    to_payload,
)

DENSE = "dense"
SPARSE = "sparse"
_UPSERT_BATCH = 64


class QdrantChunkIndex:
    """`ChunkIndex` on Qdrant: one dense and one sparse (BM25-style, server-side IDF) vector per
    chunk, fused with reciprocal rank fusion. Every read and write goes through the live alias, so
    re-indexing can switch collections atomically (ADR-022)."""

    def __init__(self, client: AsyncQdrantClient, *, live_alias: str) -> None:
        self._client = client
        self._alias = live_alias

    async def live_collection(self) -> str | None:
        response = await self._client.get_aliases()
        for alias in response.aliases:
            if alias.alias_name == self._alias:
                return str(alias.collection_name)
        return None

    async def create_collection(self, profile: IndexProfile) -> str:
        name = profile.collection_name
        if await self._client.collection_exists(name):
            return name
        await self._client.create_collection(
            collection_name=name,
            vectors_config={
                DENSE: models.VectorParams(size=profile.dimensions, distance=models.Distance.COSINE)
            },
            sparse_vectors_config={SPARSE: models.SparseVectorParams(modifier=models.Modifier.IDF)},
        )
        # Payload indexes first: filtering on an unindexed field is slow or rejected.
        for field in KEYWORD_FIELDS:
            await self._client.create_payload_index(
                name, field_name=field, field_schema=models.PayloadSchemaType.KEYWORD
            )
        for field in INTEGER_FIELDS:
            await self._client.create_payload_index(
                name, field_name=field, field_schema=models.PayloadSchemaType.INTEGER
            )
        return name

    async def switch_live(self, collection: str) -> str | None:
        previous = await self.live_collection()
        operations: list[models.AliasOperations] = []
        if previous is not None:
            operations.append(
                models.DeleteAliasOperation(delete_alias=models.DeleteAlias(alias_name=self._alias))
            )
        operations.append(
            models.CreateAliasOperation(
                create_alias=models.CreateAlias(collection_name=collection, alias_name=self._alias)
            )
        )
        await self._client.update_collection_aliases(change_aliases_operations=operations)
        return previous

    async def drop_collection(self, collection: str) -> None:
        await self._client.delete_collection(collection)

    async def upsert(self, items: Sequence[IndexedChunk], *, collection: str | None = None) -> None:
        target = collection or self._alias
        for start in range(0, len(items), _UPSERT_BATCH):
            points = [
                models.PointStruct(
                    id=str(item.chunk.id),
                    vector={
                        DENSE: list(item.dense),
                        SPARSE: models.SparseVector(
                            indices=list(item.sparse.indices), values=list(item.sparse.values)
                        ),
                    },
                    payload=to_payload(item),
                )
                for item in items[start : start + _UPSERT_BATCH]
            ]
            await self._client.upsert(collection_name=target, points=points, wait=True)

    async def set_version_state(
        self, *, version_id: UUID, status: str, effective_from: date, effective_to: date | None
    ) -> None:
        await self._client.set_payload(
            collection_name=self._alias,
            payload={
                "status": status,
                "effective_from_ord": date_to_ordinal(effective_from),
                "effective_to_ord": date_to_ordinal(effective_to),
            },
            points=by_field("version_id", str(version_id)),
            wait=True,
        )

    async def delete_document(self, document_id: UUID) -> None:
        await self._client.delete(
            collection_name=self._alias,
            points_selector=models.FilterSelector(filter=by_field("document_id", str(document_id))),
            wait=True,
        )

    async def search(self, query: SearchQuery) -> list[SearchHit]:
        flt = access_filter(query.principal, query.today)
        sparse = models.SparseVector(
            indices=list(query.sparse.indices), values=list(query.sparse.values)
        )
        if query.mode is SearchMode.DENSE:
            response = await self._client.query_points(
                collection_name=self._alias,
                query=list(query.dense),
                using=DENSE,
                query_filter=flt,
                limit=query.limit,
                with_payload=True,
            )
        elif query.mode is SearchMode.SPARSE:
            if query.sparse.is_empty:
                return []
            response = await self._client.query_points(
                collection_name=self._alias,
                query=sparse,
                using=SPARSE,
                query_filter=flt,
                limit=query.limit,
                with_payload=True,
            )
        else:
            prefetch = [
                models.Prefetch(
                    query=list(query.dense), using=DENSE, filter=flt, limit=query.candidates
                )
            ]
            if not query.sparse.is_empty:
                prefetch.append(
                    models.Prefetch(query=sparse, using=SPARSE, filter=flt, limit=query.candidates)
                )
            response = await self._client.query_points(
                collection_name=self._alias,
                prefetch=prefetch,
                query=models.FusionQuery(fusion=models.Fusion.RRF),
                query_filter=flt,
                limit=query.limit,
                with_payload=True,
            )
        return [
            hit_from_payload(point.payload, point.score)
            for point in response.points
            if point.payload is not None
        ]

    async def count(self, *, version_id: UUID | None = None) -> int:
        result = await self._client.count(
            collection_name=self._alias,
            count_filter=by_field("version_id", str(version_id)) if version_id else None,
            exact=True,
        )
        return int(result.count)
