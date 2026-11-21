from uuid import UUID


class IngestionError(Exception):
    """Base class for expected, user-facing ingestion problems."""


class UnsupportedFileTypeError(IngestionError):
    def __init__(self, extension: str, supported: frozenset[str]) -> None:
        shown = extension or "(none)"
        allowed = ", ".join(sorted(supported))
        super().__init__(f"unsupported file type {shown}; supported: {allowed}")


class DuplicateContentError(IngestionError):
    """The same file content is already registered under another document key."""

    def __init__(self, existing_document_key: str) -> None:
        super().__init__(f"identical content already exists as document '{existing_document_key}'")
        self.existing_document_key = existing_document_key


class EmptyDocumentError(IngestionError):
    """The parser found no extractable text (for example a scanned PDF)."""


class VersionNotFoundError(IngestionError):
    def __init__(self, version_id: UUID) -> None:
        super().__init__(f"document version {version_id} not found")
