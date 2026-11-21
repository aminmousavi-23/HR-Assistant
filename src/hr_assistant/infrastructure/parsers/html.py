import copy

from bs4 import BeautifulSoup, Tag

from hr_assistant.domain.documents import Block, BlockKind, ParsedDocument

_BLOCK_TAGS = ["h1", "h2", "h3", "h4", "h5", "h6", "p", "li", "table", "pre"]
_NOISE_TAGS = ["script", "style", "noscript", "template", "nav", "footer"]


def _text(element: Tag) -> str:
    return " ".join(element.get_text().split())


def _list_item_text(item: Tag) -> str:
    """Text of a list item without the items of nested lists (those are emitted separately)."""
    clone = copy.copy(item)
    for nested in clone.find_all(["ul", "ol"]):
        nested.decompose()
    return _text(clone)


def _table_text(table: Tag) -> str:
    rows: list[str] = []
    for tr in table.find_all("tr"):
        cells = [_text(cell) for cell in tr.find_all(["th", "td"])]
        if any(cells):
            rows.append(" | ".join(cells))
    return "\n".join(rows)


class HtmlParser:
    """HTML using only the standard-library parser backend (no native dependencies)."""

    name = "html"
    extensions = frozenset({".html", ".htm"})

    def parse(self, content: bytes, *, filename: str) -> ParsedDocument:
        soup = BeautifulSoup(content, "html.parser")
        for noise in soup.find_all(_NOISE_TAGS):
            noise.decompose()
        for line_break in soup.find_all("br"):
            line_break.replace_with("\n")

        root = soup.body or soup
        blocks: list[Block] = []
        for element in root.find_all(_BLOCK_TAGS):
            name = element.name
            if name != "table" and element.find_parent("table") is not None:
                continue  # table cells are emitted with their table
            if name == "p" and element.find_parent("li") is not None:
                continue  # paragraphs inside list items are part of the item
            if name == "table":
                text = _table_text(element)
                kind, level = BlockKind.TABLE, 0
            elif name == "li":
                text, kind, level = _list_item_text(element), BlockKind.LIST_ITEM, 0
            elif name.startswith("h"):
                text, kind, level = _text(element), BlockKind.HEADING, int(name[1])
            else:
                text, kind, level = _text(element), BlockKind.PARAGRAPH, 0
            if text:
                blocks.append(Block(kind, text, level))
        return ParsedDocument(tuple(blocks), self.name)
