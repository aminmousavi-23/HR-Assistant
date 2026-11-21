"""Guards against drift between domain enums, ORM models and the hand-written migrations."""

from pathlib import Path

from hr_assistant.domain.access import Role
from hr_assistant.domain.documents import VersionStatus
from hr_assistant.infrastructure.postgres.document_models import VERSION_STATUSES
from hr_assistant.infrastructure.postgres.models import USER_ROLES

MIGRATIONS = Path(__file__).resolve().parents[3] / "migrations" / "versions"


def test_database_roles_match_the_domain_roles() -> None:
    assert set(USER_ROLES) == {role.value for role in Role}


def test_version_statuses_are_listed_in_the_migration() -> None:
    migration = next(MIGRATIONS.glob("*_0002_documents.py")).read_text(encoding="utf-8")

    assert tuple(status.value for status in VersionStatus) == VERSION_STATUSES
    assert all(f"'{status}'" in migration for status in VERSION_STATUSES)
