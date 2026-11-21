"""Parsing of ingestion manifests (a JSON list of files and their metadata). No file reads."""

from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

from hr_assistant.domain.access import AccessLevel
from hr_assistant.domain.documents import DocType, DocumentMetadata


@dataclass(frozen=True, slots=True)
class ManifestEntry:
    path: Path
    document_key: str
    metadata: DocumentMetadata


def _optional_date(value: str | None) -> date | None:
    return date.fromisoformat(value) if value else None


def parse_manifest(data: dict[str, Any], base_dir: Path) -> list[ManifestEntry]:
    """Validate the manifest and return its entries. File paths are relative to `base_dir`.

    Raises ValueError naming the offending entry.
    """
    entries = data.get("documents")
    if not isinstance(entries, list) or not entries:
        raise ValueError("manifest must contain a non-empty 'documents' list")
    result: list[ManifestEntry] = []
    for index, entry in enumerate(entries, start=1):
        try:
            metadata = DocumentMetadata(
                title=entry["title"],
                doc_type=DocType(entry["doc_type"]),
                department=entry["department"],
                access_level=AccessLevel(entry.get("access_level", "all_employees")),
                allowed_departments=frozenset(entry.get("allowed_departments", [])),
                effective_from=_optional_date(entry.get("effective_from")),
                effective_to=_optional_date(entry.get("effective_to")),
                version_label=entry.get("version_label"),
            )
            result.append(ManifestEntry(base_dir / entry["file"], entry["document_key"], metadata))
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(f"manifest entry #{index}: {type(exc).__name__}: {exc}") from exc
    return result
