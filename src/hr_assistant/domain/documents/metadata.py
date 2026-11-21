from dataclasses import dataclass
from datetime import date
from enum import StrEnum

from hr_assistant.domain.access import AccessLevel


class DocType(StrEnum):
    POLICY = "policy"
    PROCEDURE = "procedure"
    FORM = "form"
    FAQ = "faq"
    HANDBOOK = "handbook"
    NOTICE = "notice"
    OTHER = "other"


@dataclass(frozen=True, slots=True)
class DocumentMetadata:
    """Business metadata supplied when a document version is uploaded.

    `allowed_departments` empty means every department may read it (subject to `access_level`).
    """

    title: str
    doc_type: DocType
    department: str
    access_level: AccessLevel = AccessLevel.ALL_EMPLOYEES
    allowed_departments: frozenset[str] = frozenset()
    effective_from: date | None = None
    effective_to: date | None = None
    version_label: str | None = None

    def __post_init__(self) -> None:
        if not self.title.strip():
            raise ValueError("title must not be empty")
        if not self.department.strip():
            raise ValueError("department must not be empty")
        if (
            self.effective_from is not None
            and self.effective_to is not None
            and self.effective_to < self.effective_from
        ):
            raise ValueError("effective_to must not be before effective_from")
