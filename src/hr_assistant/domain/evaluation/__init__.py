"""Retrieval evaluation: golden cases, metrics, reports and dataset validation (pure Python)."""

from hr_assistant.domain.evaluation.cases import (
    Category,
    EvalCase,
    Evidence,
    load_jsonl,
    parse_cases,
)
from hr_assistant.domain.evaluation.metrics import (
    CaseResult,
    RetrievedChunk,
    evidence_matches,
    hit_at,
    ndcg_at,
    percentile,
    recall_at,
    reciprocal_rank,
    score_case,
)
from hr_assistant.domain.evaluation.report import (
    Comparison,
    EvalReport,
    Summary,
    check_thresholds,
    compare_reports,
    dataset_fingerprint,
    format_summary,
    report_from_dict,
    report_to_dict,
    summarize,
)
from hr_assistant.domain.evaluation.validation import find_dataset_problems

__all__ = [
    "CaseResult",
    "Category",
    "Comparison",
    "EvalCase",
    "EvalReport",
    "Evidence",
    "RetrievedChunk",
    "Summary",
    "check_thresholds",
    "compare_reports",
    "dataset_fingerprint",
    "evidence_matches",
    "find_dataset_problems",
    "format_summary",
    "hit_at",
    "load_jsonl",
    "ndcg_at",
    "parse_cases",
    "percentile",
    "recall_at",
    "reciprocal_rank",
    "report_from_dict",
    "report_to_dict",
    "score_case",
    "summarize",
]
