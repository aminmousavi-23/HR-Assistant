import re

from hr_assistant.domain.documents import Block, BlockKind, ParsedDocument
from hr_assistant.infrastructure.parsers.text_decoding import decode_text

_BLANK_LINE = re.compile(r"\n\s*\n")


class TextParser:
    """Plain text: blank lines separate paragraphs; hard-wrapped lines are joined."""

    name = "text"
    extensions = frozenset({".txt"})

    def parse(self, content: bytes, *, filename: str) -> ParsedDocument:
        text = decode_text(content).replace("\r\n", "\n").replace("\r", "\n")
        blocks = tuple(
            Block(BlockKind.PARAGRAPH, " ".join(paragraph.split()))
            for paragraph in _BLANK_LINE.split(text)
            if paragraph.strip()
        )
        return ParsedDocument(blocks, self.name)
