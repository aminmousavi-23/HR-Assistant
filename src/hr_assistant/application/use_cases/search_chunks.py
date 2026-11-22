import logging
from dataclasses import dataclass
from datetime import date

from hr_assistant.application.ports.chunk_index import ChunkIndex, SearchHit, SearchQuery
from hr_assistant.application.ports.clock import Clock
from hr_assistant.application.ports.embedder import Embedder
from hr_assistant.domain.access import Principal, can_read
from hr_assistant.domain.indexing import sparse_query_vector
from hr_assistant.domain.text import analyze_text

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class SearchRequest:
    query: str
    principal: Principal
    limit: int = 5


class SearchChunks:
    """Basic hybrid search with access control, used to verify the index. Query rewriting,
    reranking and context building are added on top of this in the retrieval step."""

    def __init__(self, *, embedder: Embedder, index: ChunkIndex, clock: Clock) -> None:
        self._embedder = embedder
        self._index = index
        self._clock = clock

    async def execute(self, request: SearchRequest) -> list[SearchHit]:
        analysis = analyze_text(request.query)
        if not analysis.normalized:
            return []
        today = self._clock.now().date()
        (dense,) = await self._embedder.embed([self._embedder.format_query(analysis.normalized)])
        hits = await self._index.search(
            SearchQuery(
                dense=dense,
                sparse=sparse_query_vector(analysis.tokens),
                principal=request.principal,
                today=today,
                limit=request.limit,
            )
        )
        allowed = [hit for hit in hits if self._is_allowed(hit, request.principal, today)]
        if len(allowed) != len(hits):
            # The index filter should make this impossible; treat it as a security incident.
            logger.error("search.access_violation_filtered count=%s", len(hits) - len(allowed))
        return allowed

    @staticmethod
    def _is_allowed(hit: SearchHit, principal: Principal, today: date) -> bool:
        return (
            can_read(hit.acl, principal)
            and hit.status == "active"
            and hit.effective_from <= today
            and (hit.effective_to is None or today <= hit.effective_to)
        )
