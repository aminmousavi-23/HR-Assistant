import hashlib
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass
from statistics import fmean
from typing import Any

from hr_assistant.domain.evaluation.cases import Category
from hr_assistant.domain.evaluation.metrics import (
    REPORTED_CUTOFFS,
    CaseResult,
    hit_at,
    ndcg_at,
    percentile,
    recall_at,
    reciprocal_rank,
)


def dataset_fingerprint(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]


@dataclass(frozen=True, slots=True)
class Summary:
    cases: int
    answerable: int
    metrics: dict[str, float]


def summarize(results: Sequence[CaseResult]) -> Summary:
    """Quality metrics use answerable cases only; safety metrics use every case."""
    answerable = [r for r in results if r.answerable and r.evidence_ranks]
    metrics: dict[str, float] = {}
    for k in REPORTED_CUTOFFS:
        metrics[f"hit@{k}"] = fmean(hit_at(r, k) for r in answerable) if answerable else 0.0
        metrics[f"recall@{k}"] = fmean(recall_at(r, k) for r in answerable) if answerable else 0.0
    metrics["mrr"] = fmean(reciprocal_rank(r) for r in answerable) if answerable else 0.0
    metrics["ndcg@5"] = fmean(ndcg_at(r, 5) for r in answerable) if answerable else 0.0
    metrics["acl_violations"] = float(sum(r.acl_violations for r in results))
    metrics["stale_hits"] = float(sum(r.stale_hits for r in results))
    unanswerable_scores = [r.top_score for r in results if not r.answerable and r.top_score]
    answerable_scores = [r.top_score for r in answerable if r.top_score]
    metrics["top_score_answerable"] = fmean(answerable_scores) if answerable_scores else 0.0
    metrics["top_score_unanswerable"] = fmean(unanswerable_scores) if unanswerable_scores else 0.0
    latencies = [r.latency_ms for r in results]
    metrics["latency_p50_ms"] = percentile(latencies, 0.5)
    metrics["latency_p95_ms"] = percentile(latencies, 0.95)
    return Summary(len(results), len(answerable), metrics)


@dataclass(frozen=True, slots=True)
class EvalReport:
    label: str
    mode: str
    created_at: str
    dataset: str
    dataset_fingerprint: str
    results: tuple[CaseResult, ...]

    @property
    def summary(self) -> Summary:
        return summarize(self.results)

    def by_category(self) -> dict[str, Summary]:
        groups: dict[str, list[CaseResult]] = {}
        for result in self.results:
            groups.setdefault(result.category.value, []).append(result)
        return {name: summarize(items) for name, items in sorted(groups.items())}


def report_to_dict(report: EvalReport) -> dict[str, Any]:
    return {
        "label": report.label,
        "mode": report.mode,
        "created_at": report.created_at,
        "dataset": report.dataset,
        "dataset_fingerprint": report.dataset_fingerprint,
        "summary": report.summary.metrics,
        "results": [asdict(r) | {"category": r.category.value} for r in report.results],
    }


def report_from_dict(data: Mapping[str, Any]) -> EvalReport:
    results = tuple(
        CaseResult(
            case_id=r["case_id"],
            category=Category(r["category"]),
            answerable=r["answerable"],
            evidence_ranks=tuple(r["evidence_ranks"]),
            relevant_flags=tuple(r["relevant_flags"]),
            retrieved=tuple(r["retrieved"]),
            top_score=r["top_score"],
            acl_violations=r["acl_violations"],
            stale_hits=r["stale_hits"],
            latency_ms=r["latency_ms"],
        )
        for r in data["results"]
    )
    return EvalReport(
        label=data["label"],
        mode=data["mode"],
        created_at=data["created_at"],
        dataset=data["dataset"],
        dataset_fingerprint=data["dataset_fingerprint"],
        results=results,
    )


# ---------------------------------------------------------------- comparison and gates

_HIGHER_IS_BETTER = ("hit@", "recall@", "mrr", "ndcg@")


@dataclass(frozen=True, slots=True)
class Comparison:
    deltas: dict[str, tuple[float, float]]  # metric -> (before, after)
    regressions: tuple[str, ...]  # cases found in the top 5 before but not now
    improvements: tuple[str, ...]


def compare_reports(before: EvalReport, after: EvalReport) -> Comparison:
    first, second = before.summary.metrics, after.summary.metrics
    deltas = {name: (first[name], second[name]) for name in first if name in second}
    old = {r.case_id: r for r in before.results}
    regressions: list[str] = []
    improvements: list[str] = []
    for new in after.results:
        previous = old.get(new.case_id)
        if previous is None or not new.answerable:
            continue
        was, now = hit_at(previous, 5), hit_at(new, 5)
        if was and not now:
            regressions.append(new.case_id)
        elif now and not was:
            improvements.append(new.case_id)
    return Comparison(deltas, tuple(regressions), tuple(improvements))


def check_thresholds(summary: Summary, thresholds: Mapping[str, float]) -> list[str]:
    """Keys end in `_min` or `_max`, for example {"hit@5_min": 0.85, "acl_violations_max": 0}.
    Returns one message per violated threshold."""
    failures: list[str] = []
    for key, limit in thresholds.items():
        if key.endswith("_min"):
            name, below = key[:-4], True
        elif key.endswith("_max"):
            name, below = key[:-4], False
        else:
            raise ValueError(f"threshold '{key}' must end in _min or _max")
        value = summary.metrics.get(name)
        if value is None:
            raise ValueError(f"unknown metric '{name}' in thresholds")
        if below and value < limit:
            failures.append(f"{name} = {value:.3f} is below the minimum {limit}")
        if not below and value > limit:
            failures.append(f"{name} = {value:.3f} is above the maximum {limit}")
    return failures


def format_summary(report: EvalReport) -> str:
    """Plain-text table: overall metrics followed by one row per category."""
    columns = ("hit@1", "hit@3", "hit@5", "recall@5", "mrr", "ndcg@5")
    header = f"{'':16}{'cases':>6}" + "".join(f"{c:>10}" for c in columns)
    title = (
        f"{report.label} [{report.mode}] dataset {report.dataset} ({report.dataset_fingerprint})"
    )
    lines = [title, header]

    def row(name: str, summary: Summary) -> str:
        values = "".join(f"{summary.metrics[c]:>10.3f}" for c in columns)
        return f"{name:16}{summary.answerable:>6}{values}"

    lines.append(row("ALL (answerable)", report.summary))
    lines.extend(row(name, s) for name, s in report.by_category().items())
    metrics = report.summary.metrics
    lines.append(
        f"acl_violations={metrics['acl_violations']:.0f}  stale_hits={metrics['stale_hits']:.0f}  "
        f"latency p50={metrics['latency_p50_ms']:.0f} ms  p95={metrics['latency_p95_ms']:.0f} ms"
    )
    lines.append(
        f"mean top score: answerable={metrics['top_score_answerable']:.3f}  "
        f"unanswerable={metrics['top_score_unanswerable']:.3f}"
    )
    return "\n".join(lines)
