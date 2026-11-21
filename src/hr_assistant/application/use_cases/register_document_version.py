import hashlib
import re
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from pathlib import PurePath

from hr_assistant.application.errors import DuplicateContentError, UnsupportedFileTypeError
from hr_assistant.application.parser_registry import ParserRegistry
from hr_assistant.application.ports.blob_store import BlobStore
from hr_assistant.application.ports.clock import Clock
from hr_assistant.application.ports.job_queue import JobQueue
from hr_assistant.application.ports.repositories import UnitOfWork
from hr_assistant.domain.documents import Document, DocumentMetadata, DocumentVersion, VersionStatus

_DOCUMENT_KEY = re.compile(r"^[a-z0-9][a-z0-9-]{1,118}[a-z0-9]$")
DEFAULT_MAX_FILE_BYTES = 50 * 1024 * 1024


@dataclass(frozen=True, slots=True)
class RegisterDocumentCommand:
    document_key: str  # stable slug, for example "leave-policy"; each upload becomes a new version
    filename: str
    content: bytes
    metadata: DocumentMetadata


class RegistrationOutcome(StrEnum):
    CREATED = "created"
    UNCHANGED = "unchanged"  # the latest version already has exactly this content


@dataclass(frozen=True, slots=True)
class RegistrationResult:
    outcome: RegistrationOutcome
    document_key: str
    version_id: uuid.UUID
    version_number: int
    status: VersionStatus


class RegisterDocumentVersion:
    """Accepts an uploaded file: validates it, de-duplicates by checksum, stores the raw bytes,
    creates a PENDING version and (optionally) queues background processing."""

    def __init__(
        self,
        *,
        uow_factory: Callable[[], UnitOfWork],
        blob_store: BlobStore,
        parsers: ParserRegistry,
        job_queue: JobQueue,
        clock: Clock,
        max_file_bytes: int = DEFAULT_MAX_FILE_BYTES,
    ) -> None:
        self._uow_factory = uow_factory
        self._blob_store = blob_store
        self._parsers = parsers
        self._job_queue = job_queue
        self._clock = clock
        self._max_file_bytes = max_file_bytes

    async def execute(
        self, command: RegisterDocumentCommand, *, enqueue: bool = True
    ) -> RegistrationResult:
        self._validate(command)
        checksum = hashlib.sha256(command.content).hexdigest()
        now = self._clock.now()

        async with self._uow_factory() as uow:
            document = await uow.documents.get_by_key(command.document_key)
            latest: DocumentVersion | None = None
            if document is not None:
                latest = await uow.documents.latest_version(document.id)
                if latest is not None and latest.checksum == checksum:
                    return RegistrationResult(
                        RegistrationOutcome.UNCHANGED,
                        command.document_key,
                        latest.id,
                        latest.version_number,
                        latest.status,
                    )
            existing = await uow.documents.find_by_checksum(checksum)
            if existing is not None and (document is None or existing[0].id != document.id):
                raise DuplicateContentError(existing[0].document_key)

            if document is None:
                document = Document(uuid.uuid4(), command.document_key, now)
                await uow.documents.add(document)

            version = DocumentVersion(
                id=uuid.uuid4(),
                document_id=document.id,
                version_number=(latest.version_number + 1) if latest else 1,
                status=VersionStatus.PENDING,
                checksum=checksum,
                filename=PurePath(command.filename).name,
                size_bytes=len(command.content),
                metadata=command.metadata,
                created_at=now,
            )
            await uow.documents.add_version(version)
            await self._blob_store.put(checksum, command.content)
            await uow.commit()

        if enqueue:
            await self._job_queue.enqueue_process_version(version.id)
        return RegistrationResult(
            RegistrationOutcome.CREATED,
            command.document_key,
            version.id,
            version.version_number,
            version.status,
        )

    def _validate(self, command: RegisterDocumentCommand) -> None:
        if not _DOCUMENT_KEY.match(command.document_key):
            raise ValueError(
                "document_key must be a lowercase slug (a-z, 0-9, hyphens), 3-120 characters"
            )
        if not command.content:
            raise ValueError("file is empty")
        if len(command.content) > self._max_file_bytes:
            raise ValueError(f"file is larger than {self._max_file_bytes} bytes")
        if self._parsers.for_filename(command.filename) is None:
            raise UnsupportedFileTypeError(
                PurePath(command.filename).suffix.lower(), self._parsers.supported_extensions
            )
