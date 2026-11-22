from typing import Protocol
from uuid import UUID


class JobQueue(Protocol):
    async def enqueue_process_version(self, version_id: UUID) -> None:
        """Ask a background worker to parse and chunk a registered document version."""
        ...

    async def enqueue_index_version(self, version_id: UUID) -> None:
        """Ask a background worker to embed, index and activate a chunked version."""
        ...
