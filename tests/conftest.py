import os
from pathlib import Path

import pytest


@pytest.fixture(autouse=True)
def isolated_environment(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Make every test independent of the developer's shell and local `.env` file."""
    for key in [k for k in os.environ if k.startswith("HR_")]:
        monkeypatch.delenv(key)
    monkeypatch.chdir(tmp_path)  # pydantic-settings looks for `.env` in the working directory
