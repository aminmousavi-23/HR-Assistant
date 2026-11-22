"""Conversion between index items and the JSON payload stored with each point.

Dates are stored as integers (`date.toordinal()`) so the validity window can be filtered with
numeric ranges. An open end is stored as the largest possible date.
"""

from collections.abc import Mapping
from datetime import date
from typing import Any
from uuid import UUID

from hr_assistant.application.ports.chunk_index import IndexedChunk, SearchHit
from hr_assistant.domain.access import AclSpec, Role

NO_END_ORDINAL = date.max.toordinal()

KEYWORD_FIELDS = (
    "status",
    "allowed_roles",
    "allowed_departments",
    "document_id",
    "version_id",
    "document_key",
)
INTEGER_FIELDS = ("effective_from_ord", "effective_to_ord")


def date_to_ordinal(value: date | None) -> int:
    return NO_END_ORDINAL if value is None else value.toordinal()


def ordinal_to_end(value: int) -> date | None:
    return None if value >= NO_END_ORDINAL else date.fromordinal(value)


def to_payload(item: IndexedChunk) -> dict[str, Any]:
    chunk = item.chunk
    return {
        "chunk_id": str(chunk.id),
        "document_id": str(item.document_id),
        "version_id": str(chunk.version_id),
        "document_key": item.document_key,
        "title": item.title,
        "version_number": item.version_number,
        "version_label": item.version_label,
        "doc_type": item.doc_type,
        "department": item.department,
        "ordinal": chunk.ordinal,
        "language": chunk.language.value,
        "section_path": list(chunk.section_path),
        "page_start": chunk.page_start,
        "page_end": chunk.page_end,
        "text": chunk.text,
        "normalized_text": chunk.normalized_text,
        "content_hash": chunk.content_hash,
        "allowed_roles": sorted(role.value for role in item.acl.roles),
        "allowed_departments": sorted(item.acl.departments),
        "status": item.status,
        "effective_from_ord": date_to_ordinal(item.effective_from),
        "effective_to_ord": date_to_ordinal(item.effective_to),
        "normalizer_version": item.normalizer_version,
        "chunker_version": item.chunker_version,
    }


def hit_from_payload(payload: Mapping[str, Any], score: float) -> SearchHit:
    return SearchHit(
        chunk_id=UUID(payload["chunk_id"]),
        score=score,
        document_key=payload["document_key"],
        title=payload["title"],
        version_number=int(payload["version_number"]),
        section_path=tuple(payload["section_path"]),
        page_start=payload.get("page_start"),
        page_end=payload.get("page_end"),
        text=payload["text"],
        normalized_text=payload["normalized_text"],
        language=payload["language"],
        acl=AclSpec(
            roles=frozenset(Role(value) for value in payload["allowed_roles"]),
            departments=frozenset(payload["allowed_departments"]),
        ),
        status=payload["status"],
        effective_from=date.fromordinal(int(payload["effective_from_ord"])),
        effective_to=ordinal_to_end(int(payload["effective_to_ord"])),
    )
