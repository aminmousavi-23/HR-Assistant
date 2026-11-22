"""Register, chunk, embed, index and search with the real PostgreSQL, Qdrant and Ollama.

Needs `uv run poe infra-up`, `uv run poe db-upgrade` and the embedding model pulled in Ollama.
Uses a random alias and document keys, and removes what it created."""

import contextlib
from pathlib import Path
from urllib.parse import urlparse
from uuid import uuid4

import pytest
from qdrant_client import models

from hr_assistant.application.use_cases.register_document_version import RegisterDocumentCommand
from hr_assistant.application.use_cases.search_chunks import SearchRequest
from hr_assistant.bootstrap.container import build_container
from hr_assistant.domain.access import AccessLevel, Principal, Role
from hr_assistant.domain.documents import DocType, DocumentMetadata
from hr_assistant.infrastructure.qdrant.client import create_qdrant_client
from tests.integration.support import load_dev_settings, require_service

pytestmark = pytest.mark.integration


async def test_documents_are_searchable_only_by_the_roles_allowed_to_read_them(
    tmp_path: Path,
) -> None:
    base = load_dev_settings()
    alias = f"it_live_{uuid4().hex[:8]}"
    settings = base.model_copy(update={"blob_store_path": tmp_path, "qdrant_live_alias": alias})
    qdrant = urlparse(settings.qdrant_url)
    ollama = urlparse(settings.ollama_base_url)
    require_service(settings.postgres_host, settings.postgres_port, "postgres")
    require_service(qdrant.hostname or "127.0.0.1", qdrant.port or 6333, "qdrant")
    require_service(ollama.hostname or "127.0.0.1", ollama.port or 11434, "ollama")

    container = build_container(settings)
    marker = uuid4().hex[:10]
    keys = {"public": f"it-pub-{marker}", "managers": f"it-mgr-{marker}"}
    try:
        for key, level, topic in (
            (keys["public"], AccessLevel.ALL_EMPLOYEES, "kindergarten allowance"),
            (keys["managers"], AccessLevel.MANAGERS, "promotion calibration"),
        ):
            metadata = DocumentMetadata(
                title=f"Test {key}", doc_type=DocType.POLICY, department="HR", access_level=level
            )
            content = f"# {topic}\n\nThe {topic} rules are described here. Reference {marker}.\n"
            registered = await container.register_document_version.execute(
                RegisterDocumentCommand(key, "doc.md", content.encode(), metadata), enqueue=False
            )
            await container.process_document_version.execute(
                registered.version_id, enqueue_indexing=False
            )
            await container.index_document_version.execute(registered.version_id)

        employee = Principal(Role.EMPLOYEE, "Sales")
        manager = Principal(Role.MANAGER, "Sales")
        employee_hits = await container.search_chunks.execute(
            SearchRequest("promotion calibration rules", employee, limit=10)
        )
        manager_hits = await container.search_chunks.execute(
            SearchRequest("promotion calibration rules", manager, limit=10)
        )

        assert keys["managers"] not in {h.document_key for h in employee_hits}
        assert keys["managers"] in {h.document_key for h in manager_hits}
        assert keys["public"] in {h.document_key for h in employee_hits}
    finally:
        for key in keys.values():
            with contextlib.suppress(Exception):  # cleanup must not hide the real failure
                await container.delete_document.execute(key)
        client = create_qdrant_client(settings.qdrant_url)
        await client.update_collection_aliases(
            change_aliases_operations=[
                models.DeleteAliasOperation(delete_alias=models.DeleteAlias(alias_name=alias))
            ]
        )
        await client.close()
        for callback in container.shutdown_callbacks:
            await callback()
