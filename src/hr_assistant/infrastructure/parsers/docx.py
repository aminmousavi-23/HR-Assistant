import io
import re

from docx import Document
from docx.table import Table
from docx.text.paragraph import Paragraph

from hr_assistant.domain.documents import Block, BlockKind, ParsedDocument

_HEADING_STYLE = re.compile(r"^Heading (\d)$")


class DocxParser:
    """Word documents: heading styles give the structure; tables keep their rows."""

    name = "docx"
    extensions = frozenset({".docx"})

    def parse(self, content: bytes, *, filename: str) -> ParsedDocument:
        document = Document(io.BytesIO(content))
        blocks: list[Block] = []

        for item in document.iter_inner_content():
            if isinstance(item, Table):
                text = self._table_text(item)
                if text:
                    blocks.append(Block(BlockKind.TABLE, text))

            elif isinstance(item, Paragraph):
                block = self._paragraph_block(item)
                if block is not None:
                    blocks.append(block)

        return ParsedDocument(tuple(blocks), self.name)

    @staticmethod
    def _paragraph_block(paragraph: Paragraph) -> Block | None:
        text = " ".join(paragraph.text.split())

        if not text:
            return None

        style_name = paragraph.style.name if paragraph.style is not None else ""

        if style_name == "Title":
            return Block(BlockKind.HEADING, text, 1)

        match = _HEADING_STYLE.match(style_name or "")
        if match:
            return Block(BlockKind.HEADING, text, int(match.group(1)))

        # python-docx has no public numbering API, so the underlying XML element is inspected.
        properties = paragraph._p.pPr

        if (style_name or "").startswith("List") or (
            properties is not None and properties.numPr is not None
        ):
            return Block(BlockKind.LIST_ITEM, text)

        return Block(BlockKind.PARAGRAPH, text)

    @staticmethod
    def _table_text(table: Table) -> str:
        rows: list[str] = []

        for row in table.rows:
            cells: list[str] = []

            for cell in row.cells:
                text = " ".join(cell.text.split())

                if not cells or text != cells[-1]:
                    cells.append(text)

            if any(cells):
                rows.append(" | ".join(cells))

        return "\n".join(rows)
