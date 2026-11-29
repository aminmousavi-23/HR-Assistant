import time
from collections.abc import Awaitable, Callable, Sequence

from hr_assistant.application.ports.chunk_index import SearchMode
from hr_assistant.application.ports.clock import Clock
from hr_assistant.application.use_cases.search_chunks import SearchOutcome, SearchRequest
from hr_assistant.domain.evaluation import (
    EvalCase,
    EvalReport,
    RetrievedChunk,
    dataset_fingerprint,
    score_case,
)

SearchFunction = Callable[[SearchRequest], Awaitable[SearchOutcome]]


class RunRetrievalEval:
    """Runs every golden case through the real search (with each case's role and department) and
    scores the ranking. Retrieval only: no LLM is involved, so a run is deterministic and cheap."""

    def __init__(self, *, search: SearchFunction, clock: Clock) -> None:
        self._search = search
        self._clock = clock

    async def execute(
        self,
        cases: Sequence[EvalCase],
        *,
        label: str,
        mode: SearchMode,
        dataset: str,
        dataset_text: str,
        limit: int = 10,
    ) -> EvalReport:
        results = []
        for case in cases:
            started = time.perf_counter()
            outcome = await self._search(SearchRequest(case.query, case.principal, limit, mode))
            latency_ms = (time.perf_counter() - started) * 1000
            retrieved = [
                RetrievedChunk(
                    document_key=hit.document_key,
                    version_number=hit.version_number,
                    section=" > ".join(hit.section_path),
                    normalized_text=hit.normalized_text,
                    score=hit.score,
                )
                for hit in outcome.hits
            ]
            results.append(
                score_case(case, retrieved, latency_ms=latency_ms, filter_leaks=outcome.rejected)
            )
        return EvalReport(
            label=label,
            mode=mode.value,
            created_at=self._clock.now().isoformat(),
            dataset=dataset,
            dataset_fingerprint=dataset_fingerprint(dataset_text),
            results=tuple(results),
        )
