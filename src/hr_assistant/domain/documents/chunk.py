from dataclasses import dataclass
from uuid import UUID

from hr_assistant.domain.text import Language


@dataclass(frozen=True, slots=True)
class Chunk:
    """A retrievable piece of one document version.

    `text` keeps the original wording (for display and citations). `normalized_text` is what is
    embedded, indexed and sent to the LLM. `content_hash` identifies the normalized content, so
    unchanged text can reuse its embedding across document versions.
    """

    id: UUID
    version_id: UUID
    ordinal: int
    text: str
    normalized_text: str
    content_hash: str
    section_path: tuple[str, ...]
    page_start: int | None
    page_end: int | None
    language: Language
    word_count: int
