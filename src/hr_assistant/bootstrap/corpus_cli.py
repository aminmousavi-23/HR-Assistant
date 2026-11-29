"""Operate on the document corpus.

    uv run python -m hr_assistant.bootstrap.corpus_cli status
    uv run python -m hr_assistant.bootstrap.corpus_cli index
    uv run python -m hr_assistant.bootstrap.corpus_cli reindex [--drop-old]
    uv run python -m hr_assistant.bootstrap.corpus_cli delete leave-policy
    uv run python -m hr_assistant.bootstrap.corpus_cli search "annual leave" --role employee

`index` embeds and activates every version that is chunked but not indexed yet.
`reindex` builds a new collection for the current embedding settings and switches to it.
`search` is a hybrid search with the access rules of the given role and department.
"""

import argparse
import asyncio
import sys

from hr_assistant.application.errors import IngestionError
from hr_assistant.application.ports.chunk_index import SearchMode
from hr_assistant.application.use_cases.search_chunks import SearchRequest
from hr_assistant.bootstrap.container import Container, build_container
from hr_assistant.config.logging import configure_logging_from
from hr_assistant.config.settings import get_settings
from hr_assistant.domain.access import Principal, Role
from hr_assistant.domain.documents import VersionStatus

_out = sys.stdout


async def _status(container: Container) -> int:
    async with container.uow_factory() as uow:
        versions = await uow.documents.list_versions()
        keys = {}
        for version in versions:
            document = await uow.documents.get_document(version.document_id)
            keys[version.id] = document.document_key if document else "?"
    for version in versions:
        meta = version.metadata
        window = f"{meta.effective_from or '-'}..{meta.effective_to or ''}"
        indexed = "yes" if version.indexed_at else "no"
        _out.write(
            f"{keys[version.id]:28} v{version.version_number} {version.status.value:10} "
            f"chunks={version.chunk_count:<3} indexed={indexed:3} window={window}\n"
        )
        if version.error:
            _out.write(f"    error: {version.error}\n")
        for warning in version.warnings:
            _out.write(f"    warning: {warning}\n")
    return 0


async def _index(container: Container) -> int:
    async with container.uow_factory() as uow:
        pending = await uow.documents.list_versions(statuses=[VersionStatus.CHUNKED])
    failures = 0
    for version in pending:
        try:
            result = await container.index_document_version.execute(version.id)
        except Exception as exc:  # report every failure and keep going with the next version
            failures += 1
            _out.write(f"FAILED   {version.id}: {type(exc).__name__}: {exc}\n")
            continue
        _out.write(
            f"indexed  {version.id} {result.chunks_indexed} chunks "
            f"({result.embedded_new} new embeddings)\n"
        )
    if not pending:
        _out.write("nothing to index\n")
    return 1 if failures else 0


async def _reindex(container: Container, *, drop_old: bool) -> int:
    result = await container.reindex_corpus.execute(drop_previous=drop_old)
    _out.write(
        f"live collection: {result.collection} ({result.versions} versions, "
        f"{result.chunks} chunks); previous: {result.previous_collection or '-'}"
        f"{' (dropped)' if result.dropped_previous else ''}\n"
    )
    return 0


async def _delete(container: Container, key: str) -> int:
    result = await container.delete_document.execute(key)
    _out.write(f"deleted {result.document_key}: {result.versions_deleted} version(s)\n")
    return 0


async def _search(
    container: Container, query: str, role: Role, department: str, limit: int, mode: SearchMode
) -> int:
    hits = await container.search_chunks.execute(
        SearchRequest(query, Principal(role, department), limit, mode)
    )
    if not hits:
        _out.write("no results\n")
    for rank, hit in enumerate(hits, start=1):
        section = " > ".join(hit.section_path) or "-"
        snippet = " ".join(hit.text.split())[:110]
        _out.write(
            f"{rank}. [{hit.score:.3f}] {hit.document_key} v{hit.version_number} | {section}\n"
            f"   {snippet}\n"
        )
    return 0


async def _run(args: argparse.Namespace) -> int:
    settings = get_settings()
    configure_logging_from(settings)
    container = build_container(settings)
    try:
        match args.command:
            case "status":
                return await _status(container)
            case "index":
                return await _index(container)
            case "reindex":
                return await _reindex(container, drop_old=args.drop_old)
            case "delete":
                return await _delete(container, args.key)
            case _:
                return await _search(
                    container,
                    args.query,
                    Role(args.role),
                    args.department,
                    args.limit,
                    SearchMode(args.mode),
                )
    except IngestionError as exc:
        _out.write(f"ERROR: {exc}\n")
        return 1
    finally:
        for callback in container.shutdown_callbacks:
            await callback()


def main() -> int:
    parser = argparse.ArgumentParser(description="Operate on the document corpus.")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("status", help="list document versions")
    commands.add_parser("index", help="index chunked versions that are not indexed yet")
    reindex = commands.add_parser("reindex", help="build and switch to a new collection")
    reindex.add_argument("--drop-old", action="store_true", help="delete the previous collection")
    delete = commands.add_parser("delete", help="delete a document everywhere")
    delete.add_argument("key")
    search = commands.add_parser("search", help="hybrid search with access control")
    search.add_argument("query")
    search.add_argument("--role", choices=[role.value for role in Role], default="employee")
    search.add_argument("--department", default="HR")
    search.add_argument("--limit", type=int, default=5)
    search.add_argument("--mode", choices=[m.value for m in SearchMode], default="hybrid")
    return asyncio.run(_run(parser.parse_args()))


if __name__ == "__main__":
    raise SystemExit(main())
