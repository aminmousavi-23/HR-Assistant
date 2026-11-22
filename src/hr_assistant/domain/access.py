"""Roles and document access levels.

A document's `AccessLevel` is translated into the set of roles allowed to read it. That set is
stored on every chunk and enforced inside the vector-store query (ADR-010).
"""

from dataclasses import dataclass
from enum import StrEnum
from uuid import UUID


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


ALL_DEPARTMENTS = "*"  # stored in a chunk's department list when every department may read it


def normalize_department(name: str) -> str:
    """Departments are compared case-insensitively with collapsed whitespace."""
    return " ".join(name.split()).casefold()


@dataclass(frozen=True, slots=True)
class Principal:
    """The authenticated caller, as far as access control is concerned."""

    role: Role
    department: str
    user_id: UUID | None = None


@dataclass(frozen=True, slots=True)
class AclSpec:
    """Who may read a chunk: one of the roles AND (any department, or one of the listed ones)."""

    roles: frozenset[Role]
    departments: frozenset[str]  # normalized names, or {ALL_DEPARTMENTS}


def acl_for(level: AccessLevel, allowed_departments: frozenset[str]) -> AclSpec:
    departments = frozenset(normalize_department(name) for name in allowed_departments)
    return AclSpec(roles_for(level), departments or frozenset({ALL_DEPARTMENTS}))


def can_read(acl: AclSpec, principal: Principal) -> bool:
    """The single source of truth for access decisions; the index filter mirrors it, and the
    search use case re-checks every hit with it (defense in depth, ADR-010)."""
    department_ok = (
        ALL_DEPARTMENTS in acl.departments
        or normalize_department(principal.department) in acl.departments
    )
    return principal.role in acl.roles and department_ok
