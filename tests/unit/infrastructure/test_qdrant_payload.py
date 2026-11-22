from datetime import date
from uuid import UUID

from hr_assistant.application.ports.chunk_index import IndexedChunk
from hr_assistant.domain.access import AccessLevel, Role, acl_for
from hr_assistant.domain.documents import Chunk
from hr_assistant.domain.indexing import sparse_document_vector
from hr_assistant.domain.text import Language
from hr_assistant.infrastructure.qdrant.payload import (
    INTEGER_FIELDS,
    KEYWORD_FIELDS,
    NO_END_ORDINAL,
    date_to_ordinal,
    hit_from_payload,
    ordinal_to_end,
    to_payload,
)


def make_item(*, effective_to: date | None = None) -> IndexedChunk:
    chunk = Chunk(
        id=UUID(int=1),
        version_id=UUID(int=2),
        ordinal=3,
        text="مدت مرخصی ۲۶ روز است.",
        normalized_text="مدت مرخصی 26 روز است.",
        content_hash="h" * 64,
        section_path=("سیاست مرخصی", "مرخصی استحقاقی"),
        page_start=2,
        page_end=3,
        language=Language.FA,
        word_count=5,
    )
    return IndexedChunk(
        chunk=chunk,
        document_id=UUID(int=4),
        document_key="leave-policy",
        title="سیاست مرخصی",
        version_number=2,
        version_label="2.0",
        doc_type="policy",
        department="HR",
        acl=acl_for(AccessLevel.MANAGERS, frozenset({"Finance", "HR"})),
        status="active",
        effective_from=date(2026, 1, 1),
        effective_to=effective_to,
        normalizer_version="fa-en-1",
        chunker_version="struct-1:t200-m300-o30-n30",
        dense=[0.1, 0.2],
        sparse=sparse_document_vector(["مرخصی"]),
    )


def test_payload_roundtrip_restores_everything_the_search_result_needs() -> None:
    item = make_item(effective_to=date(2026, 12, 31))

    hit = hit_from_payload(to_payload(item), score=0.42)

    assert hit.chunk_id == item.chunk.id
    assert hit.score == 0.42
    assert (hit.document_key, hit.version_number, hit.title) == ("leave-policy", 2, "سیاست مرخصی")
    assert hit.section_path == ("سیاست مرخصی", "مرخصی استحقاقی")
    assert (hit.page_start, hit.page_end) == (2, 3)
    assert hit.text == item.chunk.text
    assert hit.normalized_text == item.chunk.normalized_text
    assert hit.acl == item.acl
    assert hit.status == "active"
    assert (hit.effective_from, hit.effective_to) == (date(2026, 1, 1), date(2026, 12, 31))


def test_acl_is_stored_as_plain_lists_the_filter_can_match() -> None:
    payload = to_payload(make_item())

    assert payload["allowed_roles"] == sorted(
        [Role.MANAGER.value, Role.HR_SPECIALIST.value, Role.ADMIN.value]
    )
    assert payload["allowed_departments"] == ["finance", "hr"]


def test_an_open_validity_end_is_stored_as_the_maximum_ordinal() -> None:
    payload = to_payload(make_item(effective_to=None))

    assert payload["effective_to_ord"] == NO_END_ORDINAL
    assert hit_from_payload(payload, 1.0).effective_to is None


def test_ordinal_conversions() -> None:
    assert ordinal_to_end(date_to_ordinal(date(2026, 5, 1))) == date(2026, 5, 1)
    assert date_to_ordinal(None) == NO_END_ORDINAL


def test_every_filtered_field_is_part_of_the_payload() -> None:
    payload = to_payload(make_item())

    assert set(KEYWORD_FIELDS) | set(INTEGER_FIELDS) <= set(payload)
