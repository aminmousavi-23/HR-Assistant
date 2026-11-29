"""Retrieval evaluation on the golden dataset.

    uv run python -m hr_assistant.bootstrap.eval_cli validate
    uv run python -m hr_assistant.bootstrap.eval_cli run --label baseline
    uv run python -m hr_assistant.bootstrap.eval_cli run --label baseline --mode all
    uv run python -m hr_assistant.bootstrap.eval_cli run --label gate --gate
    uv run python -m hr_assistant.bootstrap.eval_cli compare A.json B.json

`validate` checks that every evidence phrase exists in the stored chunks (so a failing case means a
retrieval problem, not a typo). `run` scores retrieval (hit@k, recall@k, MRR, nDCG, access
violations, stale versions, latency) and saves a JSON report under data/eval/reports/.
"""

import argparse
import asyncio
import json
import sys
from datetime import datetime
from pathlib import Path

from hr_assistant.application.ports.chunk_index import SearchMode
from hr_assistant.application.use_cases.run_retrieval_eval import RunRetrievalEval
from hr_assistant.application.use_cases.validate_golden_dataset import ValidateGoldenDataset
from hr_assistant.bootstrap.container import build_container
from hr_assistant.config.logging import configure_logging_from
from hr_assistant.config.settings import get_settings
from hr_assistant.domain.evaluation import (
    EvalCase,
    EvalReport,
    check_thresholds,
    compare_reports,
    format_summary,
    hit_at,
    load_jsonl,
    report_from_dict,
    report_to_dict,
)

DEFAULT_DATASET = Path("eval/golden/v0.jsonl")
DEFAULT_THRESHOLDS = Path("eval/thresholds.json")
REPORT_DIR = Path("data/eval/reports")
_out = sys.stdout


async def _validate(cases: list[EvalCase]) -> list[str]:
    container = build_container(get_settings())
    try:
        return await ValidateGoldenDataset(uow_factory=container.uow_factory).execute(cases)
    finally:
        for callback in container.shutdown_callbacks:
            await callback()


async def _evaluate(
    cases: list[EvalCase],
    *,
    label: str,
    modes: list[SearchMode],
    dataset: Path,
    text: str,
    limit: int,
) -> list[EvalReport]:
    settings = get_settings()
    configure_logging_from(settings)
    container = build_container(settings)
    runner = RunRetrievalEval(
        search=container.search_chunks.search_with_diagnostics, clock=container.clock
    )
    try:
        return [
            await runner.execute(
                cases, label=label, mode=mode, dataset=dataset.name, dataset_text=text, limit=limit
            )
            for mode in modes
        ]
    finally:
        for callback in container.shutdown_callbacks:
            await callback()


def _print_misses(report: EvalReport, cases: list[EvalCase]) -> None:
    by_id = {case.id: case for case in cases}
    misses = [r for r in report.results if r.answerable and r.evidence_ranks and not hit_at(r, 5)]
    if not misses:
        return
    _out.write(f"\nanswerable cases without a hit in the top 5 ({len(misses)}):\n")
    for result in misses:
        case = by_id[result.case_id]
        wanted = ", ".join(sorted({e.document_key for e in case.expected}))
        _out.write(f"  {result.case_id} [{result.category.value}] {case.query}\n")
        _out.write(f"      wanted: {wanted}\n")
        for line in result.retrieved[:3]:
            _out.write(f"      got:    {line}\n")


def _cmd_validate(args: argparse.Namespace) -> int:
    cases = load_jsonl(args.dataset.read_text(encoding="utf-8"))
    problems = asyncio.run(_validate(cases))
    for problem in problems:
        _out.write(f"PROBLEM {problem}\n")
    _out.write(f"{len(cases)} cases checked, {len(problems)} problem(s)\n")
    return 1 if problems else 0


def _cmd_run(args: argparse.Namespace) -> int:
    text = args.dataset.read_text(encoding="utf-8")
    cases = load_jsonl(text)
    modes = list(SearchMode) if args.mode == "all" else [SearchMode(args.mode)]
    reports = asyncio.run(
        _evaluate(
            cases, label=args.label, modes=modes, dataset=args.dataset, text=text, limit=args.limit
        )
    )
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    for report in reports:
        path = REPORT_DIR / f"{stamp}_{report.label}_{report.mode}.json"
        path.write_text(json.dumps(report_to_dict(report), ensure_ascii=False, indent=1), "utf-8")
        _out.write(format_summary(report) + f"\nsaved {path}\n\n")

    main_report = next((r for r in reports if r.mode == SearchMode.HYBRID.value), reports[0])
    _print_misses(main_report, cases)
    if args.thresholds.exists():
        thresholds = json.loads(args.thresholds.read_text(encoding="utf-8"))
        failures = check_thresholds(main_report.summary, thresholds)
        _out.write("\nthresholds: " + ("PASS\n" if not failures else "FAIL\n"))
        for failure in failures:
            _out.write(f"  - {failure}\n")
        if failures and args.gate:
            return 1
    return 0


def _cmd_compare(args: argparse.Namespace) -> int:
    before = report_from_dict(json.loads(args.before.read_text(encoding="utf-8")))
    after = report_from_dict(json.loads(args.after.read_text(encoding="utf-8")))
    comparison = compare_reports(before, after)
    _out.write(f"{before.label} [{before.mode}]  ->  {after.label} [{after.mode}]\n")
    for name, (old, new) in comparison.deltas.items():
        _out.write(f"  {name:24}{old:>10.3f} -> {new:>10.3f}   ({new - old:+.3f})\n")
    _out.write(f"regressions (hit@5 lost): {', '.join(comparison.regressions) or '-'}\n")
    _out.write(f"improvements (hit@5 gained): {', '.join(comparison.improvements) or '-'}\n")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Retrieval evaluation on the golden dataset.")
    commands = parser.add_subparsers(dest="command", required=True)

    validate = commands.add_parser("validate", help="check the dataset against stored chunks")
    validate.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)

    run = commands.add_parser("run", help="score retrieval on the dataset")
    run.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    run.add_argument("--thresholds", type=Path, default=DEFAULT_THRESHOLDS)
    run.add_argument("--label", default="run")
    run.add_argument("--mode", choices=[*[m.value for m in SearchMode], "all"], default="hybrid")
    run.add_argument("--limit", type=int, default=10)
    run.add_argument("--gate", action="store_true", help="exit with 1 when a threshold fails")

    compare = commands.add_parser("compare", help="compare two saved reports")
    compare.add_argument("before", type=Path)
    compare.add_argument("after", type=Path)

    args = parser.parse_args()
    handlers = {"validate": _cmd_validate, "run": _cmd_run, "compare": _cmd_compare}
    return handlers[args.command](args)


if __name__ == "__main__":
    raise SystemExit(main())
