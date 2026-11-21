"""Document model: metadata, parsed blocks, chunks, chunker and version entities."""

from hr_assistant.domain.documents.chunk import Chunk
from hr_assistant.domain.documents.chunker import (
    CHUNKER_VERSION,
    ChunkingConfig,
    ChunkingResult,
    chunk_document,
)
from hr_assistant.domain.documents.entities import Document, DocumentVersion, VersionStatus
from hr_assistant.domain.documents.metadata import DocType, DocumentMetadata
from hr_assistant.domain.documents.parsed import Block, BlockKind, ParsedDocument

__all__ = [
    "CHUNKER_VERSION",
    "Block",
    "BlockKind",
    "Chunk",
    "ChunkingConfig",
    "ChunkingResult",
    "DocType",
    "Document",
    "DocumentMetadata",
    "DocumentVersion",
    "ParsedDocument",
    "VersionStatus",
    "chunk_document",
]
