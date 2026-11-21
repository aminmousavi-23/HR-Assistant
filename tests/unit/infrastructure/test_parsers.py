import io
from pathlib import Path

from docx import Document

from hr_assistant.domain.documents import BlockKind
from hr_assistant.infrastructure.parsers.docx import DocxParser
from hr_assistant.infrastructure.parsers.html import HtmlParser
from hr_assistant.infrastructure.parsers.markdown import MarkdownParser
from hr_assistant.infrastructure.parsers.pdf import PERSIAN_PDF_WARNING, PdfParser
from hr_assistant.infrastructure.parsers.text import TextParser
from hr_assistant.infrastructure.parsers.text_decoding import decode_text

ROOT = Path(__file__).resolve().parents[3]
ZWNJ = "\u200c"


class TestText:
    def test_paragraphs_are_split_on_blank_lines_and_wrapped_lines_are_joined(self) -> None:
        content = b"first line\nsecond line\n\n\nnext paragraph\r\n"

        doc = TextParser().parse(content, filename="a.txt")

        assert [b.text for b in doc.blocks] == ["first line second line", "next paragraph"]

    def test_decoding_handles_bom_and_legacy_persian_code_page(self) -> None:
        assert decode_text("\ufeffسلام".encode()) == "سلام"
        assert decode_text("سلام".encode("cp1256")) == "سلام"
        assert decode_text("سلام".encode("utf-16")) == "سلام"


class TestMarkdown:
    CONTENT = f"""# Title

Intro paragraph with `code` and a
soft break.

## Section {ZWNJ}two

- first item
- second item
  - nested item

1. step one

| Name | Days |
|---|---|
| Annual | 26 |
| Sick | 5 |

```
literal block
```
""".encode()

    def test_structure_is_extracted(self) -> None:
        doc = MarkdownParser().parse(self.CONTENT, filename="a.md")

        assert [(b.kind.value, b.level) for b in doc.blocks] == [
            ("heading", 1),
            ("paragraph", 0),
            ("heading", 2),
            ("list_item", 0),
            ("list_item", 0),
            ("list_item", 0),
            ("list_item", 0),
            ("table", 0),
            ("paragraph", 0),
        ]

    def test_text_content(self) -> None:
        doc = MarkdownParser().parse(self.CONTENT, filename="a.md")

        assert doc.blocks[1].text == "Intro paragraph with code and a soft break."
        assert doc.blocks[2].text == f"Section {ZWNJ}two"  # ZWNJ is preserved
        assert doc.blocks[7].text == "Name | Days\nAnnual | 26\nSick | 5"
        assert doc.blocks[8].text == "literal block"


class TestHtml:
    CONTENT = b"""<html><head><title>x</title><script>var a=1;</script></head><body>
    <nav>menu</nav>
    <h1>Policy</h1>
    <p>First<br>second line</p>
    <ul><li>Item A<ul><li>Nested B</li></ul></li><li><p>Item C</p></li></ul>
    <table><tr><th>Name</th><th>Value</th></tr><tr><td>Leave</td><td>26</td></tr></table>
    <footer>footer text</footer>
    </body></html>"""

    def test_noise_is_removed_and_structure_is_kept(self) -> None:
        doc = HtmlParser().parse(self.CONTENT, filename="a.html")

        assert [(b.kind.value, b.text) for b in doc.blocks] == [
            ("heading", "Policy"),
            ("paragraph", "First second line"),
            ("list_item", "Item A"),
            ("list_item", "Nested B"),
            ("list_item", "Item C"),
            ("table", "Name | Value\nLeave | 26"),
        ]


class TestDocx:
    @staticmethod
    def build() -> bytes:
        document = Document()
        document.add_heading("Leave policy", 0)  # Title style
        document.add_heading("Annual leave", 2)
        document.add_paragraph("Twenty six days.")
        document.add_paragraph("Bullet point", style="List Bullet")
        table = document.add_table(rows=2, cols=2)
        table.cell(0, 0).text = "Type"
        table.cell(0, 1).text = "Days"
        table.cell(1, 0).text = "Annual"
        table.cell(1, 1).text = "26"
        document.add_paragraph("")  # empty paragraphs are skipped
        buffer = io.BytesIO()
        document.save(buffer)
        return buffer.getvalue()

    def test_headings_lists_and_tables_in_document_order(self) -> None:
        doc = DocxParser().parse(self.build(), filename="a.docx")

        assert [(b.kind.value, b.level, b.text) for b in doc.blocks] == [
            ("heading", 1, "Leave policy"),
            ("heading", 2, "Annual leave"),
            ("paragraph", 0, "Twenty six days."),
            ("list_item", 0, "Bullet point"),
            ("table", 0, "Type | Days\nAnnual | 26"),
        ]

    def test_persian_sample_from_the_corpus(self) -> None:
        content = (ROOT / "samples/corpus/onboarding-guide.docx").read_bytes()

        doc = DocxParser().parse(content, filename="onboarding-guide.docx")

        assert doc.blocks[0].kind is BlockKind.HEADING
        assert any(ZWNJ in b.text for b in doc.blocks)  # ZWNJ survives DOCX parsing


class TestPdf:
    def test_english_pdf_text_and_pages(self) -> None:
        content = (ROOT / "tests/fixtures/sample_en.pdf").read_bytes()

        doc = PdfParser().parse(content, filename="sample_en.pdf")

        text = " ".join(b.text for b in doc.blocks)
        assert "Employees must submit receipts within ten working days" in text
        assert doc.page_count == 1
        assert {b.page for b in doc.blocks} == {1}
        assert doc.warnings == ()

    def test_persian_pdf_carries_the_extraction_warning(self) -> None:
        content = (ROOT / "samples/corpus/expense-policy.pdf").read_bytes()

        doc = PdfParser().parse(content, filename="expense-policy.pdf")

        assert doc.blocks
        assert PERSIAN_PDF_WARNING in doc.warnings
