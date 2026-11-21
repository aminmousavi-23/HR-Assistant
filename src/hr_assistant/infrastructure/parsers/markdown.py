from markdown_it import MarkdownIt
from markdown_it.token import Token

from hr_assistant.domain.documents import Block, BlockKind, ParsedDocument
from hr_assistant.infrastructure.parsers.text_decoding import decode_text


def _inline_text(token: Token) -> str:
    parts: list[str] = []
    for child in token.children or []:
        if child.type in ("text", "code_inline"):
            parts.append(child.content)
        elif child.type in ("softbreak", "hardbreak"):
            parts.append(" ")
        elif child.type == "image":
            parts.append(child.content)
    return " ".join("".join(parts).split())


class MarkdownParser:
    """CommonMark with tables: headings, paragraphs, list items and tables become blocks."""

    name = "markdown"
    extensions = frozenset({".md", ".markdown"})

    def parse(self, content: bytes, *, filename: str) -> ParsedDocument:
        tokens = MarkdownIt("commonmark").enable("table").parse(decode_text(content))
        blocks: list[Block] = []
        heading_level = 0
        list_depth = 0
        in_table = False
        rows: list[list[str]] = []
        row: list[str] = []

        for token in tokens:
            kind = token.type
            if kind == "heading_open":
                heading_level = int(token.tag[1])
            elif kind == "inline":
                text = _inline_text(token)
                if in_table:
                    row.append(text)
                elif not text:
                    continue
                elif heading_level:
                    blocks.append(Block(BlockKind.HEADING, text, heading_level))
                    heading_level = 0
                elif list_depth:
                    blocks.append(Block(BlockKind.LIST_ITEM, text))
                else:
                    blocks.append(Block(BlockKind.PARAGRAPH, text))
            elif kind in ("bullet_list_open", "ordered_list_open"):
                list_depth += 1
            elif kind in ("bullet_list_close", "ordered_list_close"):
                list_depth -= 1
            elif kind == "table_open":
                in_table, rows = True, []
            elif kind == "tr_open":
                row = []
            elif kind == "tr_close":
                rows.append(row)
            elif kind == "table_close":
                in_table = False
                table = "\n".join(" | ".join(cells) for cells in rows if any(cells))
                if table:
                    blocks.append(Block(BlockKind.TABLE, table))
            elif kind in ("fence", "code_block") and token.content.strip():
                blocks.append(Block(BlockKind.PARAGRAPH, " ".join(token.content.split())))
        return ParsedDocument(tuple(blocks), self.name)
