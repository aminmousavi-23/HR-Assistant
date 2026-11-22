import hashlib
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

from hr_assistant.application.errors import EmbeddingError
from hr_assistant.application.ports.chunk_index import IndexedChunk
from hr_assistant.application.ports.embedder import Embedder
from hr_assistant.application.ports.embedding_cache import EmbeddingCache
from hr_assistant.domain.access import acl_for
from hr_assistant.domain.documents import Chunk, Document, DocumentVersion
from hr_assistant.domain.indexing import sparse_document_vector
from hr_assistant.domain.text import tokenize


@dataclass(frozen=True, slots=True)
class BuiltItems:
    items: list[IndexedChunk]
    embedded: int  # vectors computed by the model in this run
    cache_hits: int  # chunks whose vector came from the cache


class ChunkIndexBuilder:
    """Turns stored chunks into index items: dense vectors (with a persistent cache) and sparse
    keyword vectors. Shared by single-version indexing and full re-indexing."""

    def __init__(
        self,
        *,
        embedder: Embedder,
        cache: EmbeddingCache,
        batch_size: int = 8,
        sparse_avg_length: float = 120.0,
    ) -> None:
        self._embedder = embedder
        self._cache = cache
        self._batch_size = batch_size
        self._sparse_avg_length = sparse_avg_length

    async def build(
        self,
        *,
        document: Document,
        version: DocumentVersion,
        chunks: Sequence[Chunk],
        today: date,
    ) -> BuiltItems:
        metadata = version.metadata
        texts = [self._embedding_text(version, chunk) for chunk in chunks]
        vectors, embedded, cache_hits = await self._vectors(texts)
        acl = acl_for(metadata.access_level, metadata.allowed_departments)
        items = [
            IndexedChunk(
                chunk=chunk,
                document_id=document.id,
                document_key=document.document_key,
                title=metadata.title,
                version_number=version.version_number,
                version_label=metadata.version_label,
                doc_type=metadata.doc_type.value,
                department=metadata.department,
                acl=acl,
                status=version.status.value,
                effective_from=metadata.effective_from or today,
                effective_to=metadata.effective_to,
                normalizer_version=version.normalizer_version or "",
                chunker_version=version.chunker_version or "",
                dense=vector,
                sparse=sparse_document_vector(
                    # headings carry key terms that the body text may not repeat
                    tokenize(" ".join(chunk.section_path)) + tokenize(chunk.normalized_text),
                    avg_length=self._sparse_avg_length,
                ),
            )
            for chunk, vector in zip(chunks, vectors, strict=True)
        ]
        return BuiltItems(items, embedded, cache_hits)

    def _embedding_text(self, version: DocumentVersion, chunk: Chunk) -> str:
        title = " > ".join([version.metadata.title, *chunk.section_path])
        return self._embedder.format_document(title=title, text=chunk.normalized_text)

    async def _vectors(self, texts: Sequence[str]) -> tuple[list[list[float]], int, int]:
        model = self._embedder.model
        hashes = [hashlib.sha256(text.encode("utf-8")).hexdigest() for text in texts]
        known = await self._cache.get_many(model, list(dict.fromkeys(hashes)))
        unique = dict(zip(hashes, texts, strict=True))
        missing = [(h, t) for h, t in unique.items() if h not in known]

        fresh: dict[str, list[float]] = {}
        for start in range(0, len(missing), self._batch_size):
            batch = missing[start : start + self._batch_size]
            embedded = await self._embedder.embed([text for _, text in batch])
            if len(embedded) != len(batch):
                raise EmbeddingError(f"asked for {len(batch)} embeddings, got {len(embedded)}")
            for (text_hash, _), vector in zip(batch, embedded, strict=True):
                if len(vector) != self._embedder.dimensions:
                    raise EmbeddingError(
                        f"expected {self._embedder.dimensions} dimensions, got {len(vector)}"
                    )
                fresh[text_hash] = vector
        if fresh:
            await self._cache.put_many(model, fresh)
        vectors = [known[h] if h in known else fresh[h] for h in hashes]
        return vectors, len(fresh), sum(1 for h in hashes if h in known)
