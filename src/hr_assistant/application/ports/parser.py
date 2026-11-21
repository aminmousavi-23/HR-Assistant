from typing import Protocol

from hr_assistant.domain.documents import ParsedDocument


class DocumentParser(Protocol):
    """Turns file bytes into format-independent blocks. Synchronous and CPU-bound: the use case
    runs it in a worker thread."""

    @property
    def name(self) -> str: ...

    @property
    def extensions(self) -> frozenset[str]: ...

    def parse(self, content: bytes, *, filename: str) -> ParsedDocument: ...
