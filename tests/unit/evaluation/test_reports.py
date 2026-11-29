import json

import pytest

from hr_assistant.domain.access import Role
from hr_assistant.domain.evaluation import (
    CaseResult,
    Category,
    EvalCase,
    EvalReport,
    Evidence,
    RetrievedChunk,
    check_thresholds,
    compare_reports,
    format_summary,
    report_from_dict,
    report_to_dict,
    score_case,
    summarize,
)

LEAVE = Evidence("leave-policy", "26 days")


def make_case(
    case_id: str, category: Category = Category.FACTUAL, *, answerable: bool = True
) -> EvalCase:
    return EvalCase(case_id, "q", category, Role.EMPLOYEE, "Sales", (LEAVE,) if answerable else ())


def result(case_id: str, found_at: int | None, category: Category = Category.FACTUAL) -> CaseResult:
    hits = [RetrievedChunk("noise", 1, "s", "x", 0.1)] * ((found_at or 6) - 1)
    if found_at:
        hits.append(RetrievedChunk("leave-policy", 1, "s", "26 days", 0.9))
    return score_case(make_case(case_id, category), hits, latency_ms=10.0)


def report(label: str, *results: CaseResult) -> EvalReport:
    return EvalReport(label, "hybrid", "2026-11-17T00:00:00+00:00", "v0", "abc", tuple(results))


def test_summary_uses_only_answerable_cases_for_quality_metrics() -> None:
    unanswerable = score_case(
        make_case("u1", Category.UNANSWERABLE, answerable=False),
        [RetrievedChunk("noise", 1, "s", "x", 0.2)],
        latency_ms=1,
    )

    summary = summarize([result("a", 1), result("b", None), unanswerable])

    assert summary.cases == 3
    assert summary.answerable == 2
    assert summary.metrics["hit@5"] == 0.5
    assert summary.metrics["mrr"] == 0.5
    assert summary.metrics["top_score_unanswerable"] == 0.2


def test_summary_of_nothing_is_all_zero() -> None:
    summary = summarize([])

    assert summary.cases == 0
    assert summary.metrics["hit@5"] == 0.0


def test_categories_are_summarized_separately() -> None:
    rep = report("x", result("a", 1), result("b", None, Category.TABLE))

    groups = rep.by_category()

    assert groups["factual"].metrics["hit@5"] == 1.0
    assert groups["table"].metrics["hit@5"] == 0.0


def test_report_survives_a_json_roundtrip() -> None:
    rep = report("x", result("a", 2), result("b", None))

    restored = report_from_dict(json.loads(json.dumps(report_to_dict(rep))))

    assert restored == rep


def test_comparison_lists_regressions_and_improvements_by_case() -> None:
    before = report("old", result("a", 1), result("b", None), result("c", 1))
    after = report("new", result("a", None), result("b", 2), result("c", 1))

    comparison = compare_reports(before, after)

    assert comparison.regressions == ("a",)
    assert comparison.improvements == ("b",)
    assert comparison.deltas["hit@5"] == (2 / 3, 2 / 3)


def test_thresholds_report_every_violation() -> None:
    summary = summarize([result("a", 1), result("b", None)])

    thresholds = {"hit@5_min": 0.9, "mrr_min": 0.1, "acl_violations_max": 0}
    failures = check_thresholds(summary, thresholds)

    assert len(failures) == 1
    assert "hit@5" in failures[0]


def test_invalid_thresholds_are_rejected() -> None:
    summary = summarize([])

    with pytest.raises(ValueError, match="_min or _max"):
        check_thresholds(summary, {"hit@5": 0.5})
    with pytest.raises(ValueError, match="unknown metric"):
        check_thresholds(summary, {"speed_min": 1})


def test_formatted_summary_lists_overall_and_category_rows() -> None:
    text = format_summary(report("baseline", result("a", 1), result("b", 3, Category.TABLE)))

    assert "baseline [hybrid]" in text
    assert "ALL (answerable)" in text
    assert "table" in text
    assert "acl_violations=0" in text
