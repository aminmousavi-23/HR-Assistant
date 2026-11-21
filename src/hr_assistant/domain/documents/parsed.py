from dataclasses import dataclass
from enum import StrEnum


class BlockKind(StrEnum):
    HEADING = "heading"
    PARAGRAPH = "paragraph"
    LIST_ITEM = "list_item"
    TABLE = "table"  # rows separated by "\n", cells by " | "; the first row is the header


@dataclass(frozen=True, slots=True)
class Block:
    kind: BlockKind
    text: str
    level: int = 0  # heading level 1..6, otherwise 0
    page: int | None = None  # 1-based page number when the format has pages


@dataclass(frozen=True, slots=True)
class ParsedDocument:
    """Format-independent result of parsing a file."""

    blocks: tuple[Block, ...]
    parser_name: str
    page_count: int | None = None
    warnings: tuple[str, ...] = ()
