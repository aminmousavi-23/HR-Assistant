from datetime import UTC, datetime


class SystemClock:
    """Adapter for the `Clock` port backed by the system clock."""

    def now(self) -> datetime:
        return datetime.now(UTC)
