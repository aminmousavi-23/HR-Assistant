import logging
from dataclasses import dataclass
from datetime import date

from hr_assistant.application.ports.chunk_index import (
    ChunkIndex,
    SearchHit,
    SearchMode,
    SearchQuery,
)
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
    mode: SearchMode = SearchMode.HYBRID


@dataclass(frozen=True, slots=True)
class SearchOutcome:
    hits: list[SearchHit]
    rejected: int  # hits the index returned although the caller may not see them (a filter bug)


class SearchChunks:
    """Basic hybrid search with access control. Query rewriting, reranking and context building are
    added on top of this in the retrieval step."""

    def __init__(self, *, embedder: Embedder, index: ChunkIndex, clock: Clock) -> None:
        self._embedder = embedder
        self._index = index
        self._clock = clock

    async def execute(self, request: SearchRequest) -> list[SearchHit]:
        return (await self.search_with_diagnostics(request)).hits

    async def search_with_diagnostics(self, request: SearchRequest) -> SearchOutcome:
        """Like `execute`, but also reports how many hits the second access check had to drop.
        The evaluation harness counts those as access-control failures of the index filter."""
        analysis = analyze_text(request.query)
        if not analysis.normalized:
            return SearchOutcome([], 0)
        today = self._clock.now().date()
        (dense,) = await self._embedder.embed([self._embedder.format_query(analysis.normalized)])
        hits = await self._index.search(
            SearchQuery(
                dense=dense,
                sparse=sparse_query_vector(analysis.tokens),
                principal=request.principal,
                today=today,
                limit=request.limit,
                mode=request.mode,
            )
        )
        allowed = [hit for hit in hits if self._is_allowed(hit, request.principal, today)]
        rejected = len(hits) - len(allowed)
        if rejected:
            # The index filter should make this impossible; treat it as a security incident.
            logger.error("search.access_violation_filtered count=%s", rejected)
        return SearchOutcome(allowed, rejected)

    @staticmethod
    def _is_allowed(hit: SearchHit, principal: Principal, today: date) -> bool:
        return (
            can_read(hit.acl, principal)
            and hit.status == "active"
            and hit.effective_from <= today
            and (hit.effective_to is None or today <= hit.effective_to)
        )
