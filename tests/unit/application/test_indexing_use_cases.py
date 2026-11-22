from dataclasses import replace
from datetime import date
from uuid import UUID

import pytest

from hr_assistant.application.errors import (
    DocumentNotFoundError,
    IndexingError,
    IndexProfileMismatchError,
    NotReadyForIndexingError,
)
from hr_assistant.application.ports.chunk_index import IndexedChunk
from hr_assistant.application.use_cases.search_chunks import SearchRequest
from hr_assistant.domain.access import AccessLevel, Principal, Role
from hr_assistant.domain.documents import DocType, DocumentMetadata, VersionStatus
from tests.unit.application.fakes import NOW
from tests.unit.application.world import (
    World,
    command,
    ingest,
    make_world,
    profile_for,
    reindex_with,
    restricted,
)

EMPLOYEE = Principal(Role.EMPLOYEE, "Sales")
MANAGER = Principal(Role.MANAGER, "Sales")


def dated(start: date | None, end: date | None = None, title: str = "Leave") -> DocumentMetadata:
    return DocumentMetadata(
        title=title,
        doc_type=DocType.POLICY,
        department="HR",
        effective_from=start,
        effective_to=end,
    )


def live_items(world: World) -> dict[UUID, IndexedChunk]:
    assert world.index.live is not None
    return dict(world.index.collections[world.index.live])


async def test_first_indexing_creates_the_live_collection_and_activates_the_version() -> None:
    world = make_world()
    version_id = await ingest(world, b"# Leave\n\nTwenty six days of leave.")

    result = await world.index_version.execute(version_id)

    version = world.store.versions[version_id]
    assert world.index.live == profile_for().collection_name
    assert result.status is VersionStatus.ACTIVE
    assert version.status is VersionStatus.ACTIVE
    assert version.index_collection == world.index.live
    assert version.indexed_at == NOW
    assert version.metadata.effective_from == NOW.date()  # open start becomes the activation day
    assert await world.index.count(version_id=version_id) == result.chunks_indexed >= 1
    assert all(item.status == "active" for item in live_items(world).values())
    assert world.epoch.value == 1


async def test_indexing_twice_is_idempotent() -> None:
    world = make_world()
    version_id = await ingest(world)
    await world.index_version.execute(version_id)
    count = await world.index.count()

    again = await world.index_version.execute(version_id)

    assert await world.index.count() == count
    assert again.embedded_new == 0  # everything came from the embedding cache


async def test_unchanged_text_in_a_new_version_reuses_embeddings() -> None:
    world = make_world()
    first = await ingest(world, b"# Leave\n\nAlpha paragraph stays.\n\n## Extra\n\nOld text.")
    await world.index_version.execute(first)
    embedded_before = len(world.embedder.texts_embedded)

    second = await ingest(world, b"# Leave\n\nAlpha paragraph stays.\n\n## Extra\n\nNew text.")
    result = await world.index_version.execute(second)

    assert result.chunks_indexed == 2
    assert result.embedded_new == 1  # only the changed section is embedded again
    assert len(world.embedder.texts_embedded) == embedded_before + 1


async def test_new_version_closes_the_validity_window_of_the_previous_one() -> None:
    world = make_world()
    v1 = await ingest(world, b"# Leave\n\nTwenty one days.", metadata=dated(date(2025, 1, 1)))
    await world.index_version.execute(v1)

    v2 = await ingest(world, b"# Leave\n\nTwenty six days.", metadata=dated(date(2026, 1, 1)))
    await world.index_version.execute(v2)

    old = world.store.versions[v1]
    assert old.status is VersionStatus.SUPERSEDED
    assert old.metadata.effective_to == date(2025, 12, 31)
    states = {i.chunk.version_id: i for i in live_items(world).values()}
    assert states[v1].status == "superseded"
    assert states[v2].status == "active"
    assert states[v1].effective_to == date(2025, 12, 31)


async def test_a_future_version_does_not_remove_the_current_one() -> None:
    world = make_world()
    v1 = await ingest(world, b"# Leave\n\nCurrent rule.", metadata=dated(date(2026, 1, 1)))
    await world.index_version.execute(v1)
    v2 = await ingest(world, b"# Leave\n\nFuture rule.", metadata=dated(date(2027, 1, 1)))

    await world.index_version.execute(v2)

    assert world.store.versions[v1].status is VersionStatus.ACTIVE
    hits = await world.search.execute(SearchRequest("rule", EMPLOYEE))
    assert [h.version_number for h in hits] == [1]  # the future version is not in force yet


async def test_version_that_is_not_chunked_yet_cannot_be_indexed() -> None:
    world = make_world()
    registered = await world.register.execute(command(), enqueue=False)

    with pytest.raises(NotReadyForIndexingError):
        await world.index_version.execute(registered.version_id)


async def test_a_collection_built_with_another_profile_is_refused() -> None:
    world = make_world()
    version_id = await ingest(world)
    world.index.live = "hr_chunks_old_model_d768_deadbeef"
    world.index.collections[world.index.live] = {}

    with pytest.raises(IndexProfileMismatchError, match="reindex"):
        await world.index_version.execute(version_id)


async def test_embedding_failure_keeps_the_version_chunked_and_records_the_error() -> None:
    world = make_world()
    version_id = await ingest(world)
    world.embedder.fail = ConnectionError("ollama is down")

    with pytest.raises(IndexingError):
        await world.index_version.execute(version_id)

    version = world.store.versions[version_id]
    assert version.status is VersionStatus.CHUNKED
    assert version.error is not None
    assert version.error.startswith("index: ConnectionError")
    assert await world.index.count() == 0

    world.embedder.fail = None  # the retry succeeds and clears the error
    await world.index_version.execute(version_id)
    assert world.store.versions[version_id].error is None


async def test_vectors_with_the_wrong_size_are_rejected() -> None:
    world = make_world()
    version_id = await ingest(world)
    world.embedder.wrong_dimensions = True

    with pytest.raises(IndexingError, match="dimensions"):
        await world.index_version.execute(version_id)


# ---------------------------------------------------------------- delete


async def test_deleting_a_document_removes_it_everywhere() -> None:
    world = make_world()
    v1 = await ingest(world, b"# Leave\n\nOne.", metadata=dated(date(2025, 1, 1)))
    await world.index_version.execute(v1)
    v2 = await ingest(world, b"# Leave\n\nTwo.", metadata=dated(date(2026, 1, 1)))
    await world.index_version.execute(v2)
    epoch_before = world.epoch.value

    result = await world.delete.execute("leave-policy")

    assert result.versions_deleted == 2
    assert all(v.status is VersionStatus.DELETED for v in world.store.versions.values())
    assert all(not chunks for chunks in world.store.chunks.values())
    assert await world.index.count() == 0
    assert world.epoch.value == epoch_before + 1
    assert await world.search.execute(SearchRequest("one", EMPLOYEE)) == []


async def test_deleting_an_unknown_document_fails_clearly() -> None:
    with pytest.raises(DocumentNotFoundError):
        await make_world().delete.execute("nope-nope")


async def test_deleting_twice_is_harmless() -> None:
    world = make_world()
    await world.index_version.execute(await ingest(world))
    await world.delete.execute("leave-policy")

    again = await world.delete.execute("leave-policy")

    assert again.versions_deleted == 0


# ---------------------------------------------------------------- reindex


async def test_reindex_builds_a_new_collection_and_switches_the_alias() -> None:
    world = make_world()
    v1 = await ingest(world, b"# Leave\n\nOld.", metadata=dated(date(2025, 1, 1)))
    await world.index_version.execute(v1)
    v2 = await ingest(world, b"# Leave\n\nNew.", metadata=dated(date(2026, 1, 1)))
    await world.index_version.execute(v2)
    old_collection = world.index.live

    result = await reindex_with(world, profile_for("other-model", 4)).execute()

    assert result.previous_collection == old_collection
    assert result.collection != old_collection
    assert world.index.live == result.collection
    assert result.versions == 2
    new_items = world.index.collections[result.collection]
    # item states mirror the database
    assert {i.status for i in new_items.values()} == {"active", "superseded"}
    assert world.store.versions[v2].index_collection == result.collection
    assert old_collection in world.index.collections  # kept for rollback


async def test_reindex_can_drop_the_previous_collection() -> None:
    world = make_world()
    await world.index_version.execute(await ingest(world))
    old_collection = world.index.live

    result = await reindex_with(world, profile_for("other-model", 4)).execute(drop_previous=True)

    assert result.dropped_previous is True
    assert old_collection not in world.index.collections


# ---------------------------------------------------------------- search and access control


async def test_search_applies_role_department_and_status_rules() -> None:
    world = make_world()
    for key, level, depts in [
        ("handbook", AccessLevel.ALL_EMPLOYEES, ()),
        ("manager-guide", AccessLevel.MANAGERS, ()),
        ("finance-only", AccessLevel.ALL_EMPLOYEES, ("Finance",)),
    ]:
        content = f"# {key}\n\nText for {key}.".encode()
        version_id = await ingest(world, content, key=key, metadata=restricted(level, *depts))
        await world.index_version.execute(version_id)

    async def keys_for(principal: Principal) -> set[str]:
        hits = await world.search.execute(SearchRequest("text", principal))
        return {hit.document_key for hit in hits}

    employee_keys = await keys_for(EMPLOYEE)
    manager_keys = await keys_for(MANAGER)
    finance_keys = await keys_for(Principal(Role.EMPLOYEE, "finance"))

    assert employee_keys == {"handbook"}
    assert manager_keys == {"handbook", "manager-guide"}
    assert finance_keys == {"handbook", "finance-only"}


async def test_second_access_check_drops_hits_even_if_the_index_filter_is_broken() -> None:
    world = make_world()
    version_id = await ingest(
        world,
        b"# Secret\n\nHR only text.",
        key="hr-secret",
        metadata=restricted(AccessLevel.HR_ONLY),
    )
    await world.index_version.execute(version_id)
    world.index.leak_everything = True

    hits = await world.search.execute(SearchRequest("secret", EMPLOYEE))

    assert hits == []


async def test_blank_queries_return_nothing_without_calling_the_model() -> None:
    world = make_world()
    await world.index_version.execute(await ingest(world))

    assert await world.search.execute(SearchRequest("   ", EMPLOYEE)) == []
    assert world.embedder.texts_embedded
    assert all(not t.startswith("query:") for t in world.embedder.texts_embedded)


async def test_chunks_use_original_text_and_carry_citation_data() -> None:
    world = make_world()
    metadata = replace(restricted(AccessLevel.ALL_EMPLOYEES), title="سیاست مرخصی")
    content = "# مرخصی\n\nمدت مرخصی ۲۶ روز است.".encode()
    version_id = await ingest(world, content, metadata=metadata)
    await world.index_version.execute(version_id)

    (hit,) = await world.search.execute(SearchRequest("مرخصی", EMPLOYEE))

    assert hit.text == "مدت مرخصی ۲۶ روز است."
    assert "26" in hit.normalized_text
    assert hit.section_path == ("مرخصی",)
    assert hit.title == "سیاست مرخصی"
