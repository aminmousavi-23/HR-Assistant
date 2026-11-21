import re

import pypdfium2 as pdfium  # type: ignore[import-untyped, unused-ignore]

from hr_assistant.domain.documents import Block, BlockKind, ParsedDocument

_SENTENCE_END = re.compile(r"[.!?؟:]$")
_ARABIC_SCRIPT = re.compile("[\u0621-\u064a\u066e-\u06d3\u06fa-\u06ff]")

PERSIAN_PDF_WARNING = (
    "pdf-persian: PDF text extraction can drop ZWNJ and swap the letters of the lam-alef "
    "ligature; prefer DOCX, Markdown or HTML sources for Persian documents"
)


def _paragraphs(text: str, page: int) -> list[Block]:
    """PDF text is hard-wrapped, so lines are joined until a sentence ends."""
    blocks: list[Block] = []
    current: list[str] = []
    for line in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        line = " ".join(line.split())
        if not line:
            if current:
                blocks.append(Block(BlockKind.PARAGRAPH, " ".join(current), page=page))
                current = []
            continue
        current.append(line)
        if _SENTENCE_END.search(line):
            blocks.append(Block(BlockKind.PARAGRAPH, " ".join(current), page=page))
            current = []
    if current:
        blocks.append(Block(BlockKind.PARAGRAPH, " ".join(current), page=page))
    return blocks


class PdfParser:
    """PDF text via pypdfium2 (PDFium; permissive license, installs everywhere with pip).

    PDFs carry no heading structure, so the section path stays empty. See ADR-020 for the
    measured limitations with Persian text.
    """

    name = "pdf"
    extensions = frozenset({".pdf"})

    def parse(self, content: bytes, *, filename: str) -> ParsedDocument:
        pdf = pdfium.PdfDocument(content)
        blocks: list[Block] = []
        try:
            page_count = len(pdf)
            for index in range(page_count):
                page = pdf[index]
                try:
                    text_page = page.get_textpage()
                    try:
                        text = text_page.get_text_range()
                    finally:
                        text_page.close()
                finally:
                    page.close()
                blocks.extend(_paragraphs(text, page=index + 1))
        finally:
            pdf.close()

        warnings: list[str] = []
        if not blocks:
            warnings.append("pdf-no-text: no extractable text (scanned PDF? OCR is out of scope)")
        elif any(_ARABIC_SCRIPT.search(block.text) for block in blocks):
            warnings.append(PERSIAN_PDF_WARNING)
        return ParsedDocument(tuple(blocks), self.name, page_count, tuple(warnings))
