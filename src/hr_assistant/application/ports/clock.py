from datetime import datetime
from typing import Protocol


class Clock(Protocol):
    """Source of the current time (timezone-aware, UTC). Injected so tests can fix it."""

    def now(self) -> datetime: ...
