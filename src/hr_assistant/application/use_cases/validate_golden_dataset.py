from collections.abc import Callable, Sequence

from hr_assistant.application.ports.repositories import UnitOfWork
from hr_assistant.domain.documents import VersionStatus
from hr_assistant.domain.evaluation import EvalCase, find_dataset_problems

_SEARCHED = (VersionStatus.ACTIVE, VersionStatus.SUPERSEDED, VersionStatus.CHUNKED)


class ValidateGoldenDataset:
    """Checks the golden dataset against the chunks stored in the database."""

    def __init__(self, *, uow_factory: Callable[[], UnitOfWork]) -> None:
        self._uow_factory = uow_factory

    async def execute(self, cases: Sequence[EvalCase]) -> list[str]:
        chunks: dict[tuple[str, int], list[str]] = {}
        async with self._uow_factory() as uow:
            for version in await uow.documents.list_versions(statuses=_SEARCHED):
                document = await uow.documents.get_document(version.document_id)
                if document is None:
                    continue
                stored = await uow.chunks.list_for_version(version.id)
                key = (document.document_key, version.version_number)
                chunks[key] = [chunk.normalized_text for chunk in stored]
        return find_dataset_problems(cases, chunks)
