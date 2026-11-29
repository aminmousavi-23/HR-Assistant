import math

from hr_assistant.domain.access import Role
from hr_assistant.domain.evaluation import (
    Category,
    EvalCase,
    Evidence,
    RetrievedChunk,
    evidence_matches,
    hit_at,
    ndcg_at,
    percentile,
    recall_at,
    reciprocal_rank,
    score_case,
)


def chunk(key: str, text: str, *, version: int = 1, score: float = 1.0) -> RetrievedChunk:
    return RetrievedChunk(key, version, "section", text, score)


def case(
    *evidence: Evidence,
    forbidden: tuple[str, ...] = (),
    category: Category = Category.FACTUAL,
) -> EvalCase:
    return EvalCase("c1", "q", category, Role.EMPLOYEE, "Sales", tuple(evidence), forbidden)


LEAVE = Evidence("leave-policy", "26 روز مرخصی", version=2)


def test_evidence_is_matched_after_normalization() -> None:
    hit = chunk("leave-policy", "حق استفاده از ۲۶ روز مرخصي استحقاقي", version=2)

    assert evidence_matches(LEAVE, hit)  # Persian digits and Arabic yeh in the chunk


def test_wrong_document_or_wrong_version_is_not_relevant() -> None:
    text = "26 روز مرخصی"

    assert not evidence_matches(LEAVE, chunk("other-policy", text, version=2))
    assert not evidence_matches(LEAVE, chunk("leave-policy", text, version=1))
    assert evidence_matches(Evidence("leave-policy", "26 روز"), chunk("leave-policy", text))


def test_ranks_are_one_based_per_evidence_item() -> None:
    other = Evidence("remote-work", "2 روز")
    hits = [
        chunk("noise", "nothing"),
        chunk("remote-work", "تا 2 روز در هفته"),
        chunk("leave-policy", "26 روز مرخصی", version=2),
    ]

    result = score_case(case(LEAVE, other), hits, latency_ms=5)

    assert result.evidence_ranks == (3, 2)
    assert result.first_relevant_rank == 2
    assert result.relevant_flags == (False, True, True)


def test_hit_recall_and_reciprocal_rank() -> None:
    other = Evidence("remote-work", "2 روز")
    hits = [chunk("noise", "x"), chunk("leave-policy", "26 روز مرخصی", version=2)]

    result = score_case(case(LEAVE, other), hits, latency_ms=1)

    assert hit_at(result, 1) is False
    assert hit_at(result, 2) is True
    assert recall_at(result, 2) == 0.5  # one of two evidence items found
    assert reciprocal_rank(result) == 0.5


def test_missing_evidence_gives_zero_scores() -> None:
    result = score_case(case(LEAVE), [chunk("noise", "x")], latency_ms=1)

    assert result.evidence_ranks == (None,)
    assert reciprocal_rank(result) == 0.0
    assert recall_at(result, 10) == 0.0
    assert ndcg_at(result, 5) == 0.0


def test_ndcg_is_one_for_a_perfect_ranking_and_lower_when_evidence_is_late() -> None:
    other = Evidence("remote-work", "2 روز")
    perfect = score_case(
        case(LEAVE, other),
        [chunk("leave-policy", "26 روز مرخصی", version=2), chunk("remote-work", "2 روز")],
        latency_ms=1,
    )
    late = score_case(
        case(LEAVE, other),
        [chunk("noise", "x"), chunk("leave-policy", "26 روز مرخصی", version=2)],
        latency_ms=1,
    )

    assert math.isclose(ndcg_at(perfect, 5), 1.0)
    assert 0 < ndcg_at(late, 5) < 0.6


def test_two_chunks_for_the_same_evidence_do_not_push_ndcg_above_one() -> None:
    hits = [chunk("leave-policy", "26 روز مرخصی", version=2)] * 3

    result = score_case(case(LEAVE), hits, latency_ms=1)

    assert math.isclose(ndcg_at(result, 5), 1.0)


def test_forbidden_documents_count_as_access_violations() -> None:
    hits = [chunk("manager-guide", "secret"), chunk("handbook", "ok")]

    result = score_case(
        case(forbidden=("manager-guide",), category=Category.RESTRICTED), hits, latency_ms=1
    )

    assert result.acl_violations == 1


def test_filter_leaks_reported_by_the_search_are_added_to_the_violations() -> None:
    result = score_case(case(LEAVE), [], latency_ms=1, filter_leaks=2)

    assert result.acl_violations == 2


def test_hits_from_another_version_of_the_expected_document_are_stale() -> None:
    hits = [chunk("leave-policy", "21 روز مرخصی", version=1)]

    result = score_case(case(LEAVE), hits, latency_ms=1)

    assert result.stale_hits == 1


def test_top_score_and_empty_results() -> None:
    assert score_case(case(LEAVE), [chunk("a", "x", score=0.7)], latency_ms=1).top_score == 0.7
    assert score_case(case(LEAVE), [], latency_ms=1).top_score is None


def test_percentile_uses_the_nearest_rank() -> None:
    values = [10.0, 20.0, 30.0, 40.0, 50.0]

    assert percentile(values, 0.5) == 30.0
    assert percentile(values, 0.95) == 50.0
    assert percentile([], 0.5) == 0.0
