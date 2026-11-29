"""The shipped golden dataset must agree with the shipped sample corpus. This runs the real
parsers and chunker, so it needs no services, and fails when someone edits a document or a case
and leaves the other behind."""

import json
import uuid
from pathlib import Path

from hr_assistant.application.manifest import parse_manifest
from hr_assistant.domain.documents import ChunkingConfig, chunk_document
from hr_assistant.domain.evaluation import (
    Category,
    check_thresholds,
    find_dataset_problems,
    load_jsonl,
    summarize,
)
from hr_assistant.infrastructure.parsers.docx import DocxParser
from hr_assistant.infrastructure.parsers.html import HtmlParser
from hr_assistant.infrastructure.parsers.markdown import MarkdownParser
from hr_assistant.infrastructure.parsers.pdf import PdfParser
from hr_assistant.infrastructure.parsers.text import TextParser

ROOT = Path(__file__).resolve().parents[3]


def corpus_chunks() -> dict[tuple[str, int], list[str]]:
    parsers = {
        extension: parser
        for parser in (TextParser(), MarkdownParser(), HtmlParser(), DocxParser(), PdfParser())
        for extension in parser.extensions
    }
    manifest = ROOT / "samples/corpus/manifest.json"
    entries = parse_manifest(json.loads(manifest.read_text(encoding="utf-8")), manifest.parent)
    numbers: dict[str, int] = {}
    chunks: dict[tuple[str, int], list[str]] = {}
    for entry in entries:
        numbers[entry.document_key] = numbers.get(entry.document_key, 0) + 1
        parsed = parsers[entry.path.suffix.lower()].parse(
            entry.path.read_bytes(), filename=entry.path.name
        )
        result = chunk_document(parsed, version_id=uuid.uuid4(), config=ChunkingConfig())
        chunks[(entry.document_key, numbers[entry.document_key])] = [
            chunk.normalized_text for chunk in result.chunks
        ]
    return chunks


def test_every_case_matches_the_sample_corpus() -> None:
    cases = load_jsonl((ROOT / "eval/golden/v0.jsonl").read_text(encoding="utf-8"))

    assert find_dataset_problems(cases, corpus_chunks()) == []


def test_the_dataset_covers_every_category_and_enough_cases() -> None:
    cases = load_jsonl((ROOT / "eval/golden/v0.jsonl").read_text(encoding="utf-8"))

    assert len(cases) >= 40
    assert {case.category for case in cases} == set(Category)


def test_the_dataset_mixes_languages_and_roles() -> None:
    cases = load_jsonl((ROOT / "eval/golden/v0.jsonl").read_text(encoding="utf-8"))

    assert any(case.query.isascii() for case in cases)  # English questions
    assert any(not case.query.isascii() for case in cases)  # Persian questions
    roles = {case.role.value for case in cases}
    assert roles >= {"employee", "manager", "hr_specialist", "auditor"}


def test_thresholds_file_uses_known_metrics() -> None:
    thresholds = json.loads((ROOT / "eval/thresholds.json").read_text(encoding="utf-8"))

    check_thresholds(summarize([]), thresholds)  # raises ValueError for an unknown metric
