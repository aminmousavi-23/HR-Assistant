from collections.abc import Collection, Sequence
from types import TracebackType
from typing import Self
from uuid import UUID

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from hr_assistant.domain.access import AccessLevel
from hr_assistant.domain.documents import (
    Chunk,
    DocType,
    Document,
    DocumentMetadata,
    DocumentVersion,
    VersionStatus,
)
from hr_assistant.domain.text import Language
from hr_assistant.infrastructure.postgres.document_models import (
    ChunkModel,
    DocumentModel,
    DocumentVersionModel,
)


def _to_document(model: DocumentModel) -> Document:
    return Document(id=model.id, document_key=model.document_key, created_at=model.created_at)


def _to_version(model: DocumentVersionModel) -> DocumentVersion:
    return DocumentVersion(
        id=model.id,
        document_id=model.document_id,
        version_number=model.version_number,
        status=VersionStatus(model.status),
        checksum=model.checksum,
        filename=model.filename,
        size_bytes=model.size_bytes,
        metadata=DocumentMetadata(
            title=model.title,
            doc_type=DocType(model.doc_type),
            department=model.department,
            access_level=AccessLevel(model.access_level),
            allowed_departments=frozenset(model.allowed_departments),
            effective_from=model.effective_from,
            effective_to=model.effective_to,
            version_label=model.version_label,
        ),
        created_at=model.created_at,
        chunk_count=model.chunk_count,
        parser_name=model.parser_name,
        normalizer_version=model.normalizer_version,
        chunker_version=model.chunker_version,
        warnings=tuple(model.warnings),
        error=model.error,
        processed_at=model.processed_at,
        index_collection=model.index_collection,
        indexed_at=model.indexed_at,
    )


def _chunk_to_domain(model: ChunkModel) -> Chunk:
    return Chunk(
        id=model.id,
        version_id=model.version_id,
        ordinal=model.ordinal,
        text=model.text,
        normalized_text=model.normalized_text,
        content_hash=model.content_hash,
        section_path=tuple(model.section_path),
        page_start=model.page_start,
        page_end=model.page_end,
        language=Language(model.language),
        word_count=model.word_count,
    )


def _apply_version(model: DocumentVersionModel, version: DocumentVersion) -> None:
    metadata = version.metadata
    model.id = version.id
    model.document_id = version.document_id
    model.version_number = version.version_number
    model.version_label = metadata.version_label
    model.status = version.status.value
    model.checksum = version.checksum
    model.filename = version.filename
    model.size_bytes = version.size_bytes
    model.title = metadata.title
    model.doc_type = metadata.doc_type.value
    model.department = metadata.department
    model.access_level = metadata.access_level.value
    model.allowed_departments = sorted(metadata.allowed_departments)
    model.effective_from = metadata.effective_from
    model.effective_to = metadata.effective_to
    model.parser_name = version.parser_name
    model.normalizer_version = version.normalizer_version
    model.chunker_version = version.chunker_version
    model.chunk_count = version.chunk_count
    model.warnings = list(version.warnings)
    model.error = version.error
    model.created_at = version.created_at
    model.processed_at = version.processed_at
    model.index_collection = version.index_collection
    model.indexed_at = version.indexed_at


class SqlDocumentRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_key(self, document_key: str) -> Document | None:
        result = await self._session.execute(
            select(DocumentModel).where(DocumentModel.document_key == document_key)
        )
        model = result.scalar_one_or_none()
        return _to_document(model) if model else None

    async def get_document(self, document_id: UUID) -> Document | None:
        model = await self._session.get(DocumentModel, document_id)
        return _to_document(model) if model else None

    async def add(self, document: Document) -> None:
        self._session.add(
            DocumentModel(
                id=document.id, document_key=document.document_key, created_at=document.created_at
            )
        )
        await self._session.flush()

    async def add_version(self, version: DocumentVersion) -> None:
        model = DocumentVersionModel()
        _apply_version(model, version)
        self._session.add(model)
        await self._session.flush()

    async def update_version(self, version: DocumentVersion) -> None:
        model = await self._session.get(DocumentVersionModel, version.id)
        if model is None:
            raise LookupError(f"document version {version.id} does not exist")
        _apply_version(model, version)
        await self._session.flush()

    async def get_version(self, version_id: UUID) -> DocumentVersion | None:
        model = await self._session.get(DocumentVersionModel, version_id)
        return _to_version(model) if model else None

    async def latest_version(self, document_id: UUID) -> DocumentVersion | None:
        result = await self._session.execute(
            select(DocumentVersionModel)
            .where(DocumentVersionModel.document_id == document_id)
            .order_by(DocumentVersionModel.version_number.desc())
            .limit(1)
        )
        model = result.scalar_one_or_none()
        return _to_version(model) if model else None

    async def list_versions(
        self,
        *,
        document_id: UUID | None = None,
        statuses: Collection[VersionStatus] | None = None,
    ) -> list[DocumentVersion]:
        statement = select(DocumentVersionModel).order_by(
            DocumentVersionModel.document_id, DocumentVersionModel.version_number
        )
        if document_id is not None:
            statement = statement.where(DocumentVersionModel.document_id == document_id)
        if statuses is not None:
            statement = statement.where(
                DocumentVersionModel.status.in_([status.value for status in statuses])
            )
        result = await self._session.execute(statement)
        return [_to_version(model) for model in result.scalars()]

    async def find_by_checksum(self, checksum: str) -> tuple[Document, DocumentVersion] | None:
        result = await self._session.execute(
            select(DocumentVersionModel, DocumentModel)
            .join(DocumentModel, DocumentModel.id == DocumentVersionModel.document_id)
            .where(DocumentVersionModel.checksum == checksum)
            .limit(1)
        )
        row = result.first()
        if row is None:
            return None
        return _to_document(row[1]), _to_version(row[0])


class SqlChunkRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def replace_for_version(self, version_id: UUID, chunks: Sequence[Chunk]) -> None:
        await self._session.execute(delete(ChunkModel).where(ChunkModel.version_id == version_id))
        self._session.add_all(
            ChunkModel(
                id=chunk.id,
                version_id=chunk.version_id,
                ordinal=chunk.ordinal,
                text=chunk.text,
                normalized_text=chunk.normalized_text,
                content_hash=chunk.content_hash,
                section_path=list(chunk.section_path),
                page_start=chunk.page_start,
                page_end=chunk.page_end,
                language=chunk.language.value,
                word_count=chunk.word_count,
            )
            for chunk in chunks
        )
        await self._session.flush()

    async def list_for_version(self, version_id: UUID) -> list[Chunk]:
        result = await self._session.execute(
            select(ChunkModel)
            .where(ChunkModel.version_id == version_id)
            .order_by(ChunkModel.ordinal)
        )
        return [_chunk_to_domain(model) for model in result.scalars()]

    async def count_for_version(self, version_id: UUID) -> int:
        result = await self._session.execute(
            select(func.count()).select_from(ChunkModel).where(ChunkModel.version_id == version_id)
        )
        return int(result.scalar_one())


class SqlUnitOfWork:
    """One transaction. Leaving the block without `commit()` rolls everything back."""

    documents: SqlDocumentRepository
    chunks: SqlChunkRepository

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory
        self._session: AsyncSession | None = None

    async def __aenter__(self) -> Self:
        self._session = self._session_factory()
        self.documents = SqlDocumentRepository(self._session)
        self.chunks = SqlChunkRepository(self._session)
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        if self._session is not None:
            await self._session.rollback()  # no-op after a successful commit
            await self._session.close()
            self._session = None

    async def commit(self) -> None:
        if self._session is None:
            raise RuntimeError("unit of work is not active")
        await self._session.commit()


def create_session_factory(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    """`expire_on_commit=False` keeps loaded objects readable after the transaction ends."""
    return async_sessionmaker(engine, expire_on_commit=False)
