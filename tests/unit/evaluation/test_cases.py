import json

import pytest

from hr_assistant.domain.access import Role
from hr_assistant.domain.evaluation import Category, load_jsonl, parse_cases


def row(**overrides: object) -> dict[str, object]:
    base: dict[str, object] = {
        "id": "f01",
        "query": "How many days?",
        "category": "factual",
        "role": "employee",
        "department": "Sales",
        "expected": [{"document_key": "leave-policy", "version": 2, "text": "26 days"}],
    }
    return base | overrides


def test_a_valid_case_is_parsed() -> None:
    (case,) = parse_cases([row()])

    assert case.category is Category.FACTUAL
    assert case.role is Role.EMPLOYEE
    assert case.answerable
    assert case.expected[0].version == 2
    assert case.principal.department == "Sales"


def test_evidence_version_is_optional() -> None:
    (case,) = parse_cases([row(expected=[{"document_key": "a-b", "text": "x"}])])

    assert case.expected[0].version is None


def test_unanswerable_cases_have_no_evidence() -> None:
    (case,) = parse_cases([row(category="unanswerable", expected=[])])

    assert not case.answerable
    with pytest.raises(ValueError, match="must not list evidence"):
        parse_cases([row(category="unanswerable")])


def test_restricted_cases_need_forbidden_documents_or_evidence() -> None:
    with pytest.raises(ValueError, match="forbidden_documents"):
        parse_cases([row(category="restricted", expected=[])])

    (denied,) = parse_cases(
        [row(category="restricted", expected=[], forbidden_documents=["manager-guide"])]
    )
    (allowed,) = parse_cases([row(category="restricted")])  # a permitted caller finds the evidence
    assert denied.forbidden_documents == ("manager-guide",)
    assert allowed.answerable


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ({"id": ""}, "needs an id"),
        ({"query": "  "}, "query is empty"),
        ({"category": "nonsense"}, "bad category"),
        ({"role": "ceo"}, "bad category or role"),
        ({"expected": []}, "at least one evidence"),
        ({"expected": [{"document_key": "a-b"}]}, "missing"),
        ({"expected": [{"document_key": "", "text": "x"}]}, "needs a document_key"),
    ],
)
def test_invalid_cases_are_rejected_with_the_case_id(
    overrides: dict[str, object], message: str
) -> None:
    with pytest.raises(ValueError, match=message):
        parse_cases([row(**overrides)])


def test_duplicate_ids_are_rejected() -> None:
    with pytest.raises(ValueError, match="duplicate case id f01"):
        parse_cases([row(), row()])


def test_jsonl_ignores_blank_lines_and_reports_the_line_of_a_syntax_error() -> None:
    text = json.dumps(row(id="a1")) + "\n\n" + json.dumps(row(id="a2")) + "\n"

    assert [c.id for c in load_jsonl(text)] == ["a1", "a2"]
    with pytest.raises(ValueError, match="line 2"):
        load_jsonl(json.dumps(row()) + "\n{not json}\n")
