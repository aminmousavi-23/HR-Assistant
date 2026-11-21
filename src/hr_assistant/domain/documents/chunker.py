"""Structure-aware chunking.

- Headings define the `section_path`; a chunk never mixes two sections.
- Paragraphs, list items and tables are packed up to `target_words`; oversized blocks are split
  (sentences first, then words; tables by rows with the header repeated).
- Chunks within a section overlap by `overlap_words` so facts at a boundary stay retrievable.
- A tiny trailing piece is merged into the previous chunk of the same section.
- Exact duplicate chunks inside one version (repeated headers/footers) are dropped.

Sizes are counted in words. Use `calibrate_tokens` to relate words to embedding-model tokens.
"""

import hashlib
import re
import uuid
from dataclasses import dataclass, field

from hr_assistant.domain.documents.chunk import Chunk
from hr_assistant.domain.documents.parsed import Block, BlockKind, ParsedDocument
from hr_assistant.domain.text import detect_language, normalize_text

CHUNKER_VERSION = "struct-1"

_CHUNK_NAMESPACE = uuid.UUID("6f1c2e0a-5a43-4d7e-9a77-0c1a2b3c4d5e")
_SENTENCE_END = re.compile(r"(?<=[.!?؟])\s+")


@dataclass(frozen=True, slots=True)
class ChunkingConfig:
    target_words: int = 200
    max_words: int = 300
    overlap_words: int = 30
    min_words: int = 30

    def __post_init__(self) -> None:
        if not 0 < self.min_words <= self.target_words <= self.max_words:
            raise ValueError("require 0 < min_words <= target_words <= max_words")
        if not 0 <= self.overlap_words < self.target_words:
            raise ValueError("require 0 <= overlap_words < target_words")

    @property
    def signature(self) -> str:
        """Stored with every version: a change means the version must be re-chunked."""
        return (
            f"{CHUNKER_VERSION}:t{self.target_words}-m{self.max_words}"
            f"-o{self.overlap_words}-n{self.min_words}"
        )


@dataclass(frozen=True, slots=True)
class ChunkingResult:
    chunks: tuple[Chunk, ...]
    duplicates_dropped: int


@dataclass(frozen=True, slots=True)
class _Piece:
    text: str
    page: int | None
    is_table: bool = False

    @property
    def words(self) -> int:
        return len(self.text.split())


@dataclass(frozen=True, slots=True)
class _RawChunk:
    path: tuple[str, ...]
    text: str
    page_start: int | None
    page_end: int | None


def _pages(pieces: list[_Piece]) -> tuple[int | None, int | None]:
    pages = [piece.page for piece in pieces if piece.page is not None]
    return (min(pages), max(pages)) if pages else (None, None)


def _split_text(text: str, max_words: int) -> list[str]:
    """Split at sentence boundaries; hard-split by words only for a single huge sentence."""
    if len(text.split()) <= max_words:
        return [text]
    parts: list[str] = []
    current: list[str] = []
    for sentence in _SENTENCE_END.split(text):
        words = sentence.split()
        if len(words) > max_words:
            if current:
                parts.append(" ".join(current))
                current = []
            parts.extend(
                " ".join(words[i : i + max_words]) for i in range(0, len(words), max_words)
            )
            continue
        if current and len(current) + len(words) > max_words:
            parts.append(" ".join(current))
            current = []
        current.extend(words)
    if current:
        parts.append(" ".join(current))
    return parts


def _split_table(text: str, max_words: int) -> list[str]:
    """Split a table by rows, repeating the header row in every part."""
    lines = text.split("\n")
    if len(text.split()) <= max_words or len(lines) < 3:
        return [text]
    header, rows = lines[0], lines[1:]
    header_words = len(header.split())
    parts: list[str] = []
    group: list[str] = []
    count = header_words
    for row in rows:
        row_words = len(row.split())
        if group and count + row_words > max_words:
            parts.append("\n".join([header, *group]))
            group, count = [], header_words
        group.append(row)
        count += row_words
    if group:
        parts.append("\n".join([header, *group]))
    return parts


@dataclass
class _Builder:
    config: ChunkingConfig
    raw: list[_RawChunk] = field(default_factory=list)
    path: tuple[str, ...] = ()
    pieces: list[_Piece] = field(default_factory=list)
    words: int = 0
    overlap: _Piece | None = None

    def start_section(self, path: tuple[str, ...]) -> None:
        self.flush(section_end=True)
        self.path = path

    def add(self, piece: _Piece) -> None:
        if self.words and self.words + piece.words > self.config.target_words:
            self.flush(section_end=False)
        self.pieces.append(piece)
        self.words += piece.words

    def flush(self, *, section_end: bool) -> None:
        if not self.pieces:
            self.overlap = None
            return
        content = "\n".join(piece.text for piece in self.pieces)
        previous = self.raw[-1] if self.raw else None
        can_merge = (
            section_end
            and self.words < self.config.min_words
            and previous is not None
            and previous.path == self.path
            and len(previous.text.split()) + self.words <= self.config.max_words
        )
        if can_merge and previous is not None:
            start, end = _pages(self.pieces)
            starts = [p for p in (previous.page_start, start) if p is not None]
            ends = [p for p in (previous.page_end, end) if p is not None]
            self.raw[-1] = _RawChunk(
                self.path,
                previous.text + "\n" + content,
                min(starts) if starts else None,
                max(ends) if ends else None,
            )
        else:
            parts = ([self.overlap] if self.overlap else []) + self.pieces
            text = "\n".join(part.text for part in parts)
            start, end = _pages(parts)
            self.raw.append(_RawChunk(self.path, text, start, end))

        last = self.pieces[-1]
        keep_overlap = not section_end and self.config.overlap_words > 0 and not last.is_table
        self.overlap = self._tail(content, last.page) if keep_overlap else None
        self.pieces, self.words = [], 0

    def _tail(self, content: str, page: int | None) -> _Piece:
        words = content.split()
        return _Piece(" ".join(words[-self.config.overlap_words :]), page)


def _pieces_for(block: Block, max_words: int) -> list[_Piece]:
    if block.kind is BlockKind.TABLE:
        parts = _split_table(block.text, max_words)
        return [_Piece(part, block.page, is_table=True) for part in parts]
    return [_Piece(part, block.page) for part in _split_text(block.text, max_words)]


def chunk_document(
    parsed: ParsedDocument,
    *,
    version_id: uuid.UUID,
    config: ChunkingConfig | None = None,
) -> ChunkingResult:
    config = config or ChunkingConfig()
    builder = _Builder(config)
    headings: list[tuple[int, str]] = []

    for block in parsed.blocks:
        text = block.text.strip() if block.kind is BlockKind.TABLE else " ".join(block.text.split())
        if not text:
            continue
        if block.kind is BlockKind.HEADING:
            while headings and headings[-1][0] >= block.level:
                headings.pop()
            headings.append((block.level, text))
            builder.start_section(tuple(title for _, title in headings))
            continue
        cleaned = Block(block.kind, text, block.level, block.page)
        for piece in _pieces_for(cleaned, config.max_words):
            builder.add(piece)
    builder.flush(section_end=True)

    seen: set[str] = set()
    chunks: list[Chunk] = []
    duplicates = 0
    for raw in builder.raw:
        normalized = normalize_text(raw.text)
        if not normalized:
            continue
        content_hash = hashlib.sha256(normalized.encode("utf-8")).hexdigest()
        if content_hash in seen:
            duplicates += 1
            continue
        seen.add(content_hash)
        ordinal = len(chunks)
        chunks.append(
            Chunk(
                id=uuid.uuid5(_CHUNK_NAMESPACE, f"{version_id}:{ordinal}:{content_hash}"),
                version_id=version_id,
                ordinal=ordinal,
                text=raw.text,
                normalized_text=normalized,
                content_hash=content_hash,
                section_path=raw.path,
                page_start=raw.page_start,
                page_end=raw.page_end,
                language=detect_language(normalized),
                word_count=len(normalized.split()),
            )
        )
    return ChunkingResult(tuple(chunks), duplicates)
