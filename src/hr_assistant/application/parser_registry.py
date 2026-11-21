from collections.abc import Sequence
from pathlib import PurePath

from hr_assistant.application.ports.parser import DocumentParser


class ParserRegistry:
    """Selects a parser by file extension."""

    def __init__(self, parsers: Sequence[DocumentParser]) -> None:
        self._by_extension: dict[str, DocumentParser] = {}
        for parser in parsers:
            for extension in parser.extensions:
                if extension in self._by_extension:
                    raise ValueError(f"extension {extension} is handled by two parsers")
                self._by_extension[extension] = parser

    @property
    def supported_extensions(self) -> frozenset[str]:
        return frozenset(self._by_extension)

    def for_filename(self, filename: str) -> DocumentParser | None:
        return self._by_extension.get(PurePath(filename).suffix.lower())
