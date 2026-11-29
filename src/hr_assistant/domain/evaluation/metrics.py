"""Retrieval metrics. All pure functions; nothing here talks to the index."""

import math
from collections.abc import Sequence
from dataclasses import dataclass

from hr_assistant.domain.evaluation.cases import Category, EvalCase, Evidence
from hr_assistant.domain.text import normalize_text

REPORTED_CUTOFFS = (1, 3, 5, 10)


@dataclass(frozen=True, slots=True)
class RetrievedChunk:
    """What the evaluation needs to know about one retrieved chunk."""

    document_key: str
    version_number: int
    section: str
    normalized_text: str
    score: float


@dataclass(frozen=True, slots=True)
class CaseResult:
    case_id: str
    category: Category
    answerable: bool
    evidence_ranks: tuple[int | None, ...]  # 1-based rank of the first hit per evidence item
    relevant_flags: tuple[bool, ...]  # per retrieved position: first hit for some evidence
    retrieved: tuple[str, ...]  # "document_key v2 | section" per position, for debugging
    top_score: float | None
    acl_violations: int
    stale_hits: int
    latency_ms: float

    @property
    def first_relevant_rank(self) -> int | None:
        ranks = [rank for rank in self.evidence_ranks if rank is not None]
        return min(ranks) if ranks else None


def _squash(text: str) -> str:
    return " ".join(normalize_text(text).casefold().split())


def evidence_matches(evidence: Evidence, hit: RetrievedChunk) -> bool:
    if evidence.document_key != hit.document_key:
        return False
    if evidence.version is not None and evidence.version != hit.version_number:
        return False
    return _squash(evidence.text) in _squash(hit.normalized_text)


def score_case(
    case: EvalCase,
    hits: Sequence[RetrievedChunk],
    *,
    latency_ms: float,
    filter_leaks: int = 0,
) -> CaseResult:
    ranks: list[int | None] = []
    for evidence in case.expected:
        found_at = (i for i, hit in enumerate(hits, 1) if evidence_matches(evidence, hit))
        ranks.append(next(found_at, None))

    flags: list[bool] = []
    unmatched = list(case.expected)
    for hit in hits:
        found = next((e for e in unmatched if evidence_matches(e, hit)), None)
        flags.append(found is not None)
        if found is not None:
            unmatched.remove(found)

    forbidden = set(case.forbidden_documents)
    stale = sum(
        1
        for hit in hits
        for evidence in case.expected
        if evidence.version is not None
        and evidence.document_key == hit.document_key
        and evidence.version != hit.version_number
    )
    return CaseResult(
        case_id=case.id,
        category=case.category,
        answerable=case.answerable,
        evidence_ranks=tuple(ranks),
        relevant_flags=tuple(flags),
        retrieved=tuple(f"{h.document_key} v{h.version_number} | {h.section}" for h in hits),
        top_score=hits[0].score if hits else None,
        acl_violations=sum(1 for h in hits if h.document_key in forbidden) + filter_leaks,
        stale_hits=stale,
        latency_ms=latency_ms,
    )


def hit_at(result: CaseResult, k: int) -> bool:
    """At least one piece of evidence was found in the top k."""
    return any(rank is not None and rank <= k for rank in result.evidence_ranks)


def recall_at(result: CaseResult, k: int) -> float:
    """Share of the case's evidence items found in the top k."""
    if not result.evidence_ranks:
        return 0.0
    found = sum(1 for rank in result.evidence_ranks if rank is not None and rank <= k)
    return found / len(result.evidence_ranks)


def reciprocal_rank(result: CaseResult) -> float:
    rank = result.first_relevant_rank
    return 1.0 / rank if rank else 0.0


def ndcg_at(result: CaseResult, k: int) -> float:
    """Binary nDCG: each evidence item counts once, at the position of its first hit."""
    gains = sum(1 / math.log2(i + 2) for i, flag in enumerate(result.relevant_flags[:k]) if flag)
    ideal = sum(1 / math.log2(i + 2) for i in range(min(len(result.evidence_ranks), k)))
    return gains / ideal if ideal else 0.0


def percentile(values: Sequence[float], fraction: float) -> float:
    """Nearest-rank percentile; 0 for an empty list."""
    if not values:
        return 0.0
    ordered = sorted(values)
    index = max(0, math.ceil(fraction * len(ordered)) - 1)
    return ordered[index]
