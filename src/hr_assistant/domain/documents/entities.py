from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from uuid import UUID

from hr_assistant.domain.documents.metadata import DocumentMetadata


class VersionStatus(StrEnum):
    PENDING = "pending"  # registered, waiting for the worker
    PROCESSING = "processing"
    CHUNKED = "chunked"  # parsed and chunked, ready for indexing (Step 6)
    FAILED = "failed"
    ACTIVE = "active"  # indexed and searchable (Step 6)
    SUPERSEDED = "superseded"  # replaced by a newer active version
    DELETED = "deleted"


@dataclass(frozen=True, slots=True)
class Document:
    """A logical document (for example "leave-policy"); its content lives in versions."""

    id: UUID
    document_key: str
    created_at: datetime


@dataclass(frozen=True, slots=True)
class DocumentVersion:
    id: UUID
    document_id: UUID
    version_number: int
    status: VersionStatus
    checksum: str  # SHA-256 of the raw file; also the blob store key
    filename: str
    size_bytes: int
    metadata: DocumentMetadata
    created_at: datetime
    chunk_count: int = 0
    parser_name: str | None = None
    normalizer_version: str | None = None
    chunker_version: str | None = None
    warnings: tuple[str, ...] = ()
    error: str | None = None
    processed_at: datetime | None = None
    index_collection: str | None = None  # collection that holds this version's vectors
    indexed_at: datetime | None = None
