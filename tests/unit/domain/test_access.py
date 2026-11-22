import pytest

from hr_assistant.domain.access import (
    ALL_DEPARTMENTS,
    AccessLevel,
    Principal,
    Role,
    acl_for,
    can_read,
    normalize_department,
)


def test_empty_department_list_means_every_department() -> None:
    acl = acl_for(AccessLevel.ALL_EMPLOYEES, frozenset())

    assert acl.departments == frozenset({ALL_DEPARTMENTS})


def test_departments_are_normalized() -> None:
    acl = acl_for(AccessLevel.MANAGERS, frozenset({"  Finance ", "HR"}))

    assert acl.departments == frozenset({"finance", "hr"})
    assert normalize_department("  Human   Resources ") == "human resources"


@pytest.mark.parametrize(
    ("level", "role", "expected"),
    [
        (AccessLevel.ALL_EMPLOYEES, Role.EMPLOYEE, True),
        (AccessLevel.ALL_EMPLOYEES, Role.AUDITOR, True),
        (AccessLevel.MANAGERS, Role.EMPLOYEE, False),
        (AccessLevel.MANAGERS, Role.MANAGER, True),
        (AccessLevel.MANAGERS, Role.AUDITOR, False),
        (AccessLevel.HR_ONLY, Role.MANAGER, False),
        (AccessLevel.HR_ONLY, Role.HR_SPECIALIST, True),
        (AccessLevel.HR_ONLY, Role.ADMIN, True),
    ],
)
def test_role_matrix(level: AccessLevel, role: Role, expected: bool) -> None:
    acl = acl_for(level, frozenset())

    assert can_read(acl, Principal(role=role, department="Sales")) is expected


def test_department_restriction_applies_on_top_of_the_role() -> None:
    acl = acl_for(AccessLevel.ALL_EMPLOYEES, frozenset({"Finance"}))

    assert can_read(acl, Principal(Role.EMPLOYEE, "finance")) is True
    assert can_read(acl, Principal(Role.EMPLOYEE, " FINANCE ")) is True
    assert can_read(acl, Principal(Role.EMPLOYEE, "Sales")) is False
    assert can_read(acl, Principal(Role.MANAGER, "Sales")) is False
