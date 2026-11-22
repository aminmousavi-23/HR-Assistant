from typing import Protocol


class ContentEpoch(Protocol):
    """A counter that changes whenever searchable content changes. It is part of every answer-cache
    key, so cached answers can never outlive the documents they were built from."""

    async def bump(self) -> int: ...

    async def current(self) -> int: ...
