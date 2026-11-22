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


class DocumentNotFoundError(IngestionError):
    def __init__(self, document_key: str) -> None:
        super().__init__(f"document '{document_key}' not found")


class NotReadyForIndexingError(IngestionError):
    """Only chunked (or already active) versions can be indexed."""

    def __init__(self, version_id: UUID, status: str) -> None:
        super().__init__(f"version {version_id} has status '{status}' and cannot be indexed yet")


class IndexProfileMismatchError(IngestionError):
    """The live index was built with a different embedding setup than the current settings."""

    def __init__(self, live: str, expected: str) -> None:
        super().__init__(
            f"live collection is '{live}' but the current settings need '{expected}'; "
            "run the reindex command to build and switch to the new collection"
        )


class EmbeddingError(Exception):
    """The embedding model failed or returned unusable vectors."""


class IndexingError(Exception):
    """Embedding or index writes failed; the version stays 'chunked' and can be retried."""
