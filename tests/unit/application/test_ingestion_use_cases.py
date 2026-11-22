from dataclasses import replace
from uuid import UUID

import pytest

from hr_assistant.application.errors import (
    DuplicateContentError,
    UnsupportedFileTypeError,
    VersionNotFoundError,
)
from hr_assistant.application.use_cases.register_document_version import RegistrationOutcome
from hr_assistant.domain.documents import VersionStatus
from tests.unit.application.world import command, make_world


async def test_register_creates_a_pending_version_and_queues_a_job() -> None:
    world = make_world()

    result = await world.register.execute(command())

    assert result.outcome is RegistrationOutcome.CREATED
    assert result.version_number == 1
    assert result.status is VersionStatus.PENDING
    assert world.store.queued == [result.version_id]
    assert len(world.store.blobs) == 1


async def test_registering_identical_content_again_changes_nothing() -> None:
    world = make_world()
    first = await world.register.execute(command())

    again = await world.register.execute(command())

    assert again.outcome is RegistrationOutcome.UNCHANGED
    assert again.version_id == first.version_id
    assert len(world.store.versions) == 1
    assert len(world.store.queued) == 1


async def test_changed_content_creates_the_next_version() -> None:
    world = make_world()
    await world.register.execute(command(b"first"))

    second = await world.register.execute(command(b"second"))

    assert second.version_number == 2
    assert len(world.store.versions) == 2


async def test_same_content_under_another_key_is_rejected() -> None:
    world = make_world()
    await world.register.execute(command(b"same bytes", key="leave-policy"))

    with pytest.raises(DuplicateContentError, match="leave-policy"):
        await world.register.execute(command(b"same bytes", key="other-policy"))


async def test_unsupported_extension_is_rejected() -> None:
    world = make_world()

    with pytest.raises(UnsupportedFileTypeError):
        await world.register.execute(command(name="malware.exe"))


async def test_invalid_key_and_empty_file_are_rejected() -> None:
    world = make_world()

    with pytest.raises(ValueError, match="slug"):
        await world.register.execute(command(key="Bad Key!"))
    with pytest.raises(ValueError, match="empty"):
        await world.register.execute(command(content=b""))


async def test_enqueue_can_be_disabled_for_inline_processing() -> None:
    world = make_world()

    await world.register.execute(command(), enqueue=False)

    assert world.store.queued == []


async def test_processing_stores_chunks_and_marks_the_version_chunked() -> None:
    world = make_world()
    registered = await world.register.execute(command())

    result = await world.process.execute(registered.version_id)

    version = world.store.versions[registered.version_id]
    assert result.status is VersionStatus.CHUNKED
    assert version.status is VersionStatus.CHUNKED
    assert version.chunk_count == len(world.store.chunks[registered.version_id]) >= 1
    assert version.parser_name == "stub"
    assert version.normalizer_version
    assert version.chunker_version
    assert version.warnings == ("stub-warning",)
    assert world.store.chunks[registered.version_id][0].section_path == ("Leave",)
    assert world.store.index_queued == [registered.version_id]


async def test_indexing_is_not_queued_when_processing_inline() -> None:
    world = make_world()
    registered = await world.register.execute(command(), enqueue=False)

    await world.process.execute(registered.version_id, enqueue_indexing=False)

    assert world.store.index_queued == []


async def test_processing_twice_does_not_parse_twice() -> None:
    world = make_world()
    registered = await world.register.execute(command())
    await world.process.execute(registered.version_id)

    again = await world.process.execute(registered.version_id)

    assert again.status is VersionStatus.CHUNKED
    assert world.parser.calls == 1


async def test_parse_errors_are_recorded_not_raised() -> None:
    world = make_world()
    world.parser.error = ValueError("corrupt file")
    registered = await world.register.execute(command())

    result = await world.process.execute(registered.version_id)

    version = world.store.versions[registered.version_id]
    assert result.status is VersionStatus.FAILED
    assert version.status is VersionStatus.FAILED
    assert version.error == "ValueError: corrupt file"
    assert registered.version_id not in world.store.chunks


async def test_document_without_text_fails_with_a_clear_error() -> None:
    world = make_world()
    world.parser.blocks = ()
    registered = await world.register.execute(command())

    result = await world.process.execute(registered.version_id)

    assert result.status is VersionStatus.FAILED
    assert result.error is not None
    assert result.error.startswith("EmptyDocumentError")


async def test_failed_version_can_be_reprocessed() -> None:
    world = make_world()
    world.parser.error = ValueError("temporary")
    registered = await world.register.execute(command())
    await world.process.execute(registered.version_id)

    world.parser.error = None
    result = await world.process.execute(registered.version_id)

    assert result.status is VersionStatus.CHUNKED


async def test_version_stuck_in_processing_is_reprocessed() -> None:
    world = make_world()
    registered = await world.register.execute(command())
    stuck = replace(world.store.versions[registered.version_id], status=VersionStatus.PROCESSING)
    world.store.versions[registered.version_id] = stuck

    result = await world.process.execute(registered.version_id)

    assert result.status is VersionStatus.CHUNKED


async def test_unknown_version_raises() -> None:
    world = make_world()

    with pytest.raises(VersionNotFoundError):
        await world.process.execute(UUID(int=1))
