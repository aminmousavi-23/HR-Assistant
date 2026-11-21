"""Register and process a document against the real PostgreSQL (needs `infra-up` and
`db-upgrade`). Test documents use unique keys and content, so runs never collide; they stay in
the development database."""

from pathlib import Path
from uuid import uuid4

import pytest

from hr_assistant.application.use_cases.register_document_version import (
    RegisterDocumentCommand,
    RegistrationOutcome,
)
from hr_assistant.bootstrap.container import build_container
from hr_assistant.domain.documents import DocType, DocumentMetadata, VersionStatus
from tests.integration.support import load_dev_settings, require_service

pytestmark = pytest.mark.integration

METADATA = DocumentMetadata(title="Integration test", doc_type=DocType.POLICY, department="HR")


async def test_register_process_and_deduplicate(tmp_path: Path) -> None:
    settings = load_dev_settings().model_copy(update={"blob_store_path": tmp_path})
    require_service(settings.postgres_host, settings.postgres_port, "postgres")
    container = build_container(settings)
    try:
        key = f"it-{uuid4().hex[:12]}"
        content = f"# Title\n\nUnique paragraph {uuid4()} about annual leave days.\n".encode()
        command = RegisterDocumentCommand(key, "doc.md", content, METADATA)

        registered = await container.register_document_version.execute(command, enqueue=False)
        processed = await container.process_document_version.execute(registered.version_id)
        again = await container.register_document_version.execute(command, enqueue=False)

        assert registered.outcome is RegistrationOutcome.CREATED
        assert processed.status is VersionStatus.CHUNKED
        assert processed.chunk_count == 1
        assert again.outcome is RegistrationOutcome.UNCHANGED
        assert again.version_id == registered.version_id
    finally:
        for callback in container.shutdown_callbacks:
            await callback()
