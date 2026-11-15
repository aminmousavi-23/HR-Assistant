import logging
from collections.abc import Iterator

import pytest

from hr_assistant.config.logging import configure_logging


@pytest.fixture
def restore_root_logger() -> Iterator[None]:
    root = logging.getLogger()
    handlers, level = list(root.handlers), root.level
    yield
    root.handlers[:] = handlers
    root.setLevel(level)


@pytest.mark.usefixtures("restore_root_logger")
def test_configure_logging_is_idempotent() -> None:
    configure_logging(level="INFO", json_logs=False)
    configure_logging(level="DEBUG", json_logs=True, static_fields={"service": "test"})

    root = logging.getLogger()
    managed = [h for h in root.handlers if type(h).__name__ == "_ManagedHandler"]
    assert len(managed) == 1
    assert root.level == logging.DEBUG
