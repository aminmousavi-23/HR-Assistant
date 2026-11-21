import asyncio
import hashlib
from pathlib import Path

import pytest

from hr_assistant.infrastructure.storage.local_blob_store import LocalBlobStore


async def test_roundtrip_and_idempotent_put(tmp_path: Path) -> None:
    store = LocalBlobStore(tmp_path)
    content = "محتوا".encode()
    key = hashlib.sha256(content).hexdigest()

    await store.put(key, content)
    await store.put(key, content)

    assert await store.get(key) == content

    stored = await asyncio.to_thread(lambda: [p for p in tmp_path.rglob("*") if p.is_file()])

    assert [p.name for p in stored] == [key]  # no temporary files left behind


@pytest.mark.parametrize("bad_key", ["../etc/passwd", "abc", "G" * 64, ""])
async def test_keys_that_are_not_sha256_digests_are_rejected(
    tmp_path: Path,
    bad_key: str,
) -> None:
    store = LocalBlobStore(tmp_path)

    with pytest.raises(ValueError, match="SHA-256"):
        await store.put(bad_key, b"x")
