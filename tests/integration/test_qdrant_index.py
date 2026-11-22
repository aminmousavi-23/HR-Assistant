"""The Qdrant adapter against a real Qdrant (needs `uv run poe infra-up`). Every test creates its
own collection and alias with random names and removes them afterwards."""

from collections.abc import AsyncIterator
from datetime import date
from urllib.parse import urlparse
from uuid import UUID, uuid4

import pytest
from qdrant_client import AsyncQdrantClient, models

from hr_assistant.application.ports.chunk_index import IndexedChunk, SearchQuery
from hr_assistant.domain.access import AccessLevel, Principal, Role, acl_for
from hr_assistant.domain.documents import Chunk
from hr_assistant.domain.indexing import (
    IndexProfile,
    sparse_document_vector,
    sparse_query_vector,
)
from hr_assistant.domain.text import Language
from hr_assistant.infrastructure.qdrant.client import create_qdrant_client
from hr_assistant.infrastructure.qdrant.index import QdrantChunkIndex
from tests.integration.support import load_dev_settings, require_service

pytestmark = pytest.mark.integration

TODAY = date(2026, 11, 17)
EMPLOYEE = Principal(Role.EMPLOYEE, "Sales")
MANAGER = Principal(Role.MANAGER, "Sales")


def item(
    *,
    key: str,
    dense: list[float],
    tokens: list[str],
    version_id: UUID | None = None,
    document_id: UUID | None = None,
    level: AccessLevel = AccessLevel.ALL_EMPLOYEES,
    departments: frozenset[str] = frozenset(),
    status: str = "active",
    start: date = date(2026, 1, 1),
    end: date | None = None,
) -> IndexedChunk:
    version = version_id or uuid4()
    chunk = Chunk(
        id=uuid4(),
        version_id=version,
        ordinal=0,
        text=f"text of {key}",
        normalized_text=f"text of {key}",
        content_hash="h" * 64,
        section_path=(key,),
        page_start=None,
        page_end=None,
        language=Language.EN,
        word_count=3,
    )
    return IndexedChunk(
        chunk=chunk,
        document_id=document_id or uuid4(),
        document_key=key,
        title=key,
        version_number=1,
        version_label=None,
        doc_type="policy",
        department="HR",
        acl=acl_for(level, departments),
        status=status,
        effective_from=start,
        effective_to=end,
        normalizer_version="n",
        chunker_version="c",
        dense=dense,
        sparse=sparse_document_vector(tokens),
    )


def query(principal: Principal, dense: list[float], tokens: list[str]) -> SearchQuery:
    return SearchQuery(
        dense=dense, sparse=sparse_query_vector(tokens), principal=principal, today=TODAY
    )


@pytest.fixture
async def live() -> AsyncIterator[tuple[QdrantChunkIndex, AsyncQdrantClient, IndexProfile]]:
    settings = load_dev_settings()
    parsed = urlparse(settings.qdrant_url)
    require_service(parsed.hostname or "127.0.0.1", parsed.port or 6333, "qdrant")
    client = create_qdrant_client(settings.qdrant_url)
    alias = f"it_live_{uuid4().hex[:8]}"
    index = QdrantChunkIndex(client, live_alias=alias)
    profile = IndexProfile(f"it-model-{uuid4().hex[:6]}", 4, "n", "t")
    collection = await index.create_collection(profile)
    await index.switch_live(collection)
    yield index, client, profile
    live_name = await index.live_collection()
    await client.update_collection_aliases(
        change_aliases_operations=[
            models.DeleteAliasOperation(delete_alias=models.DeleteAlias(alias_name=alias))
        ]
    )
    for name in {collection, live_name}:
        if name:
            await client.delete_collection(name)
    await client.close()


async def test_hybrid_search_combines_meaning_and_exact_words(
    live: tuple[QdrantChunkIndex, AsyncQdrantClient, IndexProfile],
) -> None:
    index, _, _ = live
    await index.upsert(
        [
            item(key="by-meaning", dense=[1, 0, 0, 0], tokens=["alpha"]),
            item(key="by-keyword", dense=[0, 0, 1, 0], tokens=["zebra", "zebra"]),
            item(key="unrelated", dense=[0, 1, 0, 0], tokens=["omega"]),
        ]
    )

    hits = await index.search(query(EMPLOYEE, [1, 0, 0, 0], ["zebra"]))

    top_two = {hit.document_key for hit in hits[:2]}
    assert top_two == {"by-meaning", "by-keyword"}  # one found by vector, one by the rare word


async def test_role_and_department_filters_are_applied_inside_the_query(
    live: tuple[QdrantChunkIndex, AsyncQdrantClient, IndexProfile],
) -> None:
    index, _, _ = live
    await index.upsert(
        [
            item(key="everyone", dense=[1, 0, 0, 0], tokens=["x"]),
            item(key="managers", dense=[1, 0, 0, 0], tokens=["x"], level=AccessLevel.MANAGERS),
            item(key="hr-only", dense=[1, 0, 0, 0], tokens=["x"], level=AccessLevel.HR_ONLY),
            item(
                key="finance",
                dense=[1, 0, 0, 0],
                tokens=["x"],
                departments=frozenset({"Finance"}),
            ),
        ]
    )

    async def keys(principal: Principal) -> set[str]:
        hits = await index.search(query(principal, [1, 0, 0, 0], ["x"]))
        return {hit.document_key for hit in hits}

    assert await keys(EMPLOYEE) == {"everyone"}
    assert await keys(MANAGER) == {"everyone", "managers"}
    assert await keys(Principal(Role.HR_SPECIALIST, "HR")) == {"everyone", "managers", "hr-only"}
    assert await keys(Principal(Role.EMPLOYEE, " finance ")) == {"everyone", "finance"}


async def test_status_and_validity_window_decide_what_is_searchable(
    live: tuple[QdrantChunkIndex, AsyncQdrantClient, IndexProfile],
) -> None:
    index, _, _ = live
    await index.upsert(
        [
            item(key="current", dense=[1, 0, 0, 0], tokens=["x"]),
            item(key="not-active", dense=[1, 0, 0, 0], tokens=["x"], status="superseded"),
            item(key="expired", dense=[1, 0, 0, 0], tokens=["x"], end=date(2026, 6, 30)),
            item(key="future", dense=[1, 0, 0, 0], tokens=["x"], start=date(2027, 1, 1)),
        ]
    )

    hits = await index.search(query(EMPLOYEE, [1, 0, 0, 0], ["x"]))

    assert {hit.document_key for hit in hits} == {"current"}


async def test_changing_a_versions_state_changes_what_is_found(
    live: tuple[QdrantChunkIndex, AsyncQdrantClient, IndexProfile],
) -> None:
    index, _, _ = live
    version = uuid4()
    draft = item(
        key="draft", dense=[1, 0, 0, 0], tokens=["x"], version_id=version, status="chunked"
    )
    await index.upsert([draft])
    assert await index.search(query(EMPLOYEE, [1, 0, 0, 0], ["x"])) == []

    await index.set_version_state(
        version_id=version, status="active", effective_from=date(2026, 1, 1), effective_to=None
    )

    found = await index.search(query(EMPLOYEE, [1, 0, 0, 0], ["x"]))
    assert [hit.document_key for hit in found] == ["draft"]


async def test_deleting_a_document_removes_all_its_points(
    live: tuple[QdrantChunkIndex, AsyncQdrantClient, IndexProfile],
) -> None:
    index, _, _ = live
    document = uuid4()
    await index.upsert(
        [
            item(key="a", dense=[1, 0, 0, 0], tokens=["x"], document_id=document),
            item(key="b", dense=[0, 1, 0, 0], tokens=["y"], document_id=document),
            item(key="other", dense=[0, 0, 1, 0], tokens=["z"]),
        ]
    )
    assert await index.count() == 3

    await index.delete_document(document)

    assert await index.count() == 1


async def test_switching_the_alias_changes_what_searches_see(
    live: tuple[QdrantChunkIndex, AsyncQdrantClient, IndexProfile],
) -> None:
    index, _, profile = live
    await index.upsert([item(key="old", dense=[1, 0, 0, 0], tokens=["x"])])
    new_profile = IndexProfile(f"it-model-{uuid4().hex[:6]}", 4, "n", "t")
    new_collection = await index.create_collection(new_profile)
    await index.upsert(
        [item(key="new", dense=[1, 0, 0, 0], tokens=["x"])], collection=new_collection
    )

    previous = await index.switch_live(new_collection)

    assert previous == profile.collection_name
    assert await index.live_collection() == new_collection
    hits = await index.search(query(EMPLOYEE, [1, 0, 0, 0], ["x"]))
    assert {hit.document_key for hit in hits} == {"new"}
