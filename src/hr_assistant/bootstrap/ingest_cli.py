"""Register documents from a manifest file.

    uv run python -m hr_assistant.bootstrap.ingest_cli samples/corpus/manifest.json
    uv run python -m hr_assistant.bootstrap.ingest_cli samples/corpus/manifest.json --inline

Without `--inline` each new version is queued for the worker (`uv run poe worker`). With
`--inline` it is parsed and chunked right here, which is handy for development.

With `--retry`, versions that were registered earlier but never finished (pending, processing or
failed) are processed again instead of being reported as unchanged.

Manifest entries are processed in order, so list older versions of a document first.
"""

import argparse
import asyncio
import json
import sys
from pathlib import Path

from hr_assistant.application.errors import IngestionError
from hr_assistant.application.manifest import parse_manifest
from hr_assistant.application.use_cases.register_document_version import (
    RegisterDocumentCommand,
    RegistrationOutcome,
)
from hr_assistant.bootstrap.container import build_container
from hr_assistant.config.logging import configure_logging_from
from hr_assistant.config.settings import get_settings
from hr_assistant.domain.documents import VersionStatus
from hr_assistant.interface.worker.tasks import PROCESS_VERSION_TASK

_UNFINISHED = {VersionStatus.PENDING, VersionStatus.PROCESSING, VersionStatus.FAILED}


async def _run(manifest: Path, *, inline: bool, retry: bool, index: bool) -> int:
    settings = get_settings()
    configure_logging_from(settings)
    manifest_text = await asyncio.to_thread(manifest.read_text, encoding="utf-8")
    entries = parse_manifest(json.loads(manifest_text), manifest.parent)
    container = build_container(settings)
    out = sys.stdout
    failures = 0
    if not inline:
        await container.broker.startup()
    try:
        for entry in entries:
            label = f"{entry.document_key} ({entry.path.name})"
            try:
                command = RegisterDocumentCommand(
                    document_key=entry.document_key,
                    filename=entry.path.name,
                    content=await asyncio.to_thread(entry.path.read_bytes),
                    metadata=entry.metadata,
                )
                result = await container.register_document_version.execute(
                    command, enqueue=not inline
                )
            except (IngestionError, ValueError, OSError) as exc:
                failures += 1
                out.write(f"FAILED   {label}: {exc}\n")
                continue
            line = (
                f"{result.outcome.value:9}{label} v{result.version_number} [{result.status.value}]"
            )
            wants_processing = result.outcome is RegistrationOutcome.CREATED or (
                retry and result.status in _UNFINISHED
            )
            if inline and wants_processing:
                processed = await container.process_document_version.execute(
                    result.version_id, enqueue_indexing=False
                )
                line += f" -> {processed.status.value}, {processed.chunk_count} chunks"
                if processed.error:
                    failures += 1
                    line += f" ({processed.error})"
                elif index:
                    indexed = await container.index_document_version.execute(result.version_id)
                    line += f" -> indexed ({indexed.embedded_new} new embeddings)"
            elif retry and not inline and wants_processing:
                task = container.tasks[PROCESS_VERSION_TASK]
                await task.kiq(version_id=str(result.version_id))
                line += " -> queued again"
            out.write(line + "\n")
    finally:
        if not inline:
            await container.broker.shutdown()
        for callback in container.shutdown_callbacks:
            await callback()
    return 1 if failures else 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Register documents from a manifest file.")
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--inline", action="store_true", help="process immediately, no worker")
    parser.add_argument("--retry", action="store_true", help="reprocess unfinished versions")
    parser.add_argument("--index", action="store_true", help="with --inline: also embed and index")
    args = parser.parse_args()
    return asyncio.run(_run(args.manifest, inline=args.inline, retry=args.retry, index=args.index))


if __name__ == "__main__":
    raise SystemExit(main())
