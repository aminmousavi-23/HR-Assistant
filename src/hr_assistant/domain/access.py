"""Roles and document access levels.

A document's `AccessLevel` is translated into the set of roles allowed to read it. That set is
stored on every chunk and enforced inside the vector-store query (ADR-010).
"""

from enum import StrEnum


class Role(StrEnum):
    EMPLOYEE = "employee"
    MANAGER = "manager"
    HR_SPECIALIST = "hr_specialist"
    ADMIN = "admin"
    AUDITOR = "auditor"


class AccessLevel(StrEnum):
    ALL_EMPLOYEES = "all_employees"
    MANAGERS = "managers"
    HR_ONLY = "hr_only"


_ROLES_BY_LEVEL: dict[AccessLevel, frozenset[Role]] = {
    AccessLevel.ALL_EMPLOYEES: frozenset(Role),
    AccessLevel.MANAGERS: frozenset({Role.MANAGER, Role.HR_SPECIALIST, Role.ADMIN}),
    AccessLevel.HR_ONLY: frozenset({Role.HR_SPECIALIST, Role.ADMIN}),
}


def roles_for(level: AccessLevel) -> frozenset[Role]:
    """Roles that may read content with the given access level."""
    return _ROLES_BY_LEVEL[level]
