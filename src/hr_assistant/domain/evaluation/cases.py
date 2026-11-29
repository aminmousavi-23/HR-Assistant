"""Golden dataset: questions with the evidence that answers them.

Relevance is judged by evidence, not by chunk ids: a retrieved chunk is relevant if it belongs to
the expected document (and version, if given) and its normalized text contains the evidence phrase.
That keeps the dataset valid when chunk sizes, the chunker or the embedding model change.
"""

import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from hr_assistant.domain.access import Principal, Role


class Category(StrEnum):
    FACTUAL = "factual"
    VERSION = "version"  # the current rule must win over the superseded one
    TABLE = "table"
    NUMBER = "number"  # digits written in another numeral system, separators
    SPELLING = "spelling"  # Arabic letters, spacing, ZWNJ variants
    CROSS_LINGUAL = "cross_lingual"
    ENGLISH = "english"
    RESTRICTED = "restricted"  # access control
    UNANSWERABLE = "unanswerable"
    MULTI = "multi"  # several pieces of evidence are needed


@dataclass(frozen=True, slots=True)
class Evidence:
    document_key: str
    text: str
    version: int | None = None  # None: any version


@dataclass(frozen=True, slots=True)
class EvalCase:
    id: str
    query: str
    category: Category
    role: Role
    department: str
    expected: tuple[Evidence, ...] = ()
    forbidden_documents: tuple[str, ...] = ()  # this caller must never receive these
    notes: str = ""

    @property
    def answerable(self) -> bool:
        return bool(self.expected)

    @property
    def principal(self) -> Principal:
        return Principal(role=self.role, department=self.department)


def _evidence(raw: Mapping[str, Any], case_id: str) -> Evidence:
    try:
        text = str(raw["text"]).strip()
        key = str(raw["document_key"]).strip()
    except KeyError as exc:
        raise ValueError(f"case {case_id}: evidence is missing {exc}") from exc
    if not text or not key:
        raise ValueError(f"case {case_id}: evidence needs a document_key and a text")
    version = raw.get("version")
    return Evidence(key, text, int(version) if version is not None else None)


def parse_case(raw: Mapping[str, Any]) -> EvalCase:
    case_id = str(raw.get("id", "")).strip()
    if not case_id:
        raise ValueError("every case needs an id")
    query = str(raw.get("query", "")).strip()
    if not query:
        raise ValueError(f"case {case_id}: query is empty")
    try:
        category = Category(raw["category"])
        role = Role(raw["role"])
    except (KeyError, ValueError) as exc:
        raise ValueError(f"case {case_id}: bad category or role ({exc})") from exc
    expected = tuple(_evidence(e, case_id) for e in raw.get("expected", []))
    forbidden = tuple(str(k) for k in raw.get("forbidden_documents", []))
    case = EvalCase(
        id=case_id,
        query=query,
        category=category,
        role=role,
        department=str(raw.get("department", "HR")),
        expected=expected,
        forbidden_documents=forbidden,
        notes=str(raw.get("notes", "")),
    )
    _check_consistency(case)
    return case


def _check_consistency(case: EvalCase) -> None:
    if case.category is Category.UNANSWERABLE and case.expected:
        raise ValueError(f"case {case.id}: unanswerable cases must not list evidence")
    if case.category is Category.RESTRICTED and not case.forbidden_documents and not case.expected:
        raise ValueError(f"case {case.id}: restricted cases need forbidden_documents or evidence")
    if case.category not in (Category.UNANSWERABLE, Category.RESTRICTED) and not case.expected:
        raise ValueError(f"case {case.id}: this category needs at least one evidence item")


def parse_cases(rows: Sequence[Mapping[str, Any]]) -> list[EvalCase]:
    cases = [parse_case(row) for row in rows]
    seen: set[str] = set()
    for case in cases:
        if case.id in seen:
            raise ValueError(f"duplicate case id {case.id}")
        seen.add(case.id)
    return cases


def load_jsonl(text: str) -> list[EvalCase]:
    """One JSON object per line; blank lines are ignored."""
    rows: list[Mapping[str, Any]] = []
    for number, line in enumerate(text.splitlines(), start=1):
        if not line.strip():
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError as exc:
            raise ValueError(f"line {number}: invalid JSON ({exc.msg})") from exc
    return parse_cases(rows)
