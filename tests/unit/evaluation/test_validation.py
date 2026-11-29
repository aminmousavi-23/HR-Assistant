from hr_assistant.domain.access import Role
from hr_assistant.domain.evaluation import Category, EvalCase, Evidence, find_dataset_problems

CHUNKS = {
    ("leave-policy", 1): ["حق استفاده از 21 روز مرخصی"],
    ("leave-policy", 2): ["حق استفاده از 26 روز مرخصی"],
    ("manager-guide", 1): ["ارزیابی هر شش ماه"],
}


def case(*evidence: Evidence, forbidden: tuple[str, ...] = ()) -> EvalCase:
    category = Category.RESTRICTED if forbidden and not evidence else Category.FACTUAL
    return EvalCase("c1", "q", category, Role.EMPLOYEE, "HR", tuple(evidence), forbidden)


def test_a_consistent_dataset_has_no_problems() -> None:
    cases = [case(Evidence("leave-policy", "۲۶ روز مرخصی", version=2))]

    assert find_dataset_problems(cases, CHUNKS) == []


def test_unknown_documents_and_versions_are_reported() -> None:
    problems = find_dataset_problems(
        [
            case(Evidence("nope", "x")),
            case(Evidence("leave-policy", "26", version=9)),
            case(forbidden=("ghost",)),
        ],
        CHUNKS,
    )

    assert "document 'nope' does not exist" in problems[0]
    assert "no version 9" in problems[1]
    assert "forbidden document 'ghost'" in problems[2]


def test_evidence_that_is_not_in_the_expected_version_is_reported() -> None:
    problems = find_dataset_problems([case(Evidence("leave-policy", "21 روز", version=2))], CHUNKS)

    assert len(problems) == 1
    assert "evidence not found" in problems[0]


def test_evidence_without_a_version_may_match_any_version() -> None:
    assert find_dataset_problems([case(Evidence("leave-policy", "21 روز"))], CHUNKS) == []
