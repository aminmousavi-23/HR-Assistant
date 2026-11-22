from datetime import UTC, date, datetime
from uuid import UUID, uuid4

from hr_assistant.domain.access import AccessLevel
from hr_assistant.domain.documents import DocType, DocumentMetadata, DocumentVersion, VersionStatus
from hr_assistant.domain.indexing import (
    IndexProfile,
    plan_activation,
    sparse_document_vector,
    sparse_query_vector,
    term_index,
)

TODAY = date(2026, 11, 17)


# ---------------------------------------------------------------- profile


def test_collection_name_is_stable_and_readable() -> None:
    profile = IndexProfile("embeddinggemma", 768, "fa-en-1", "fa-en-1")

    same = IndexProfile("embeddinggemma", 768, "fa-en-1", "fa-en-1")
    assert profile.collection_name == same.collection_name
    assert profile.collection_name.startswith("hr_chunks_embeddinggemma_d768_")


def test_any_change_of_the_profile_changes_the_collection() -> None:
    base = IndexProfile("embeddinggemma", 768, "fa-en-1", "fa-en-1")
    variants = [
        IndexProfile("bge-m3", 768, "fa-en-1", "fa-en-1"),
        IndexProfile("embeddinggemma", 512, "fa-en-1", "fa-en-1"),
        IndexProfile("embeddinggemma", 768, "fa-en-2", "fa-en-1"),
        IndexProfile("embeddinggemma", 768, "fa-en-1", "fa-en-2"),
    ]

    names = {v.collection_name for v in variants} | {base.collection_name}
    assert len(names) == 5


def test_model_names_with_symbols_become_valid_collection_names() -> None:
    name = IndexProfile("nomic-embed-text:v1.5", 768, "n", "t").collection_name

    assert all(c.isalnum() or c in "_-" for c in name)


# ---------------------------------------------------------------- sparse vectors


def test_term_index_is_deterministic_and_32_bit() -> None:
    assert term_index("مرخصی") == term_index("مرخصی")
    assert 0 <= term_index("leave") < 2**32
    assert term_index("leave") != term_index("leaves")


def test_document_vector_has_one_entry_per_unique_term_sorted_by_index() -> None:
    vector = sparse_document_vector(["leave", "days", "leave"])

    assert len(vector.indices) == 2
    assert list(vector.indices) == sorted(vector.indices)
    assert all(value > 0 for value in vector.values)


def test_term_frequency_saturates_and_repeated_terms_weigh_more() -> None:
    once = sparse_document_vector(["a1", "b1"], avg_length=2)
    twice = sparse_document_vector(["a1", "a1"], avg_length=2)
    many = sparse_document_vector(["a1"] * 50, avg_length=50)

    weight_once = dict(zip(once.indices, once.values, strict=True))[term_index("a1")]
    weight_twice = dict(zip(twice.indices, twice.values, strict=True))[term_index("a1")]
    weight_many = dict(zip(many.indices, many.values, strict=True))[term_index("a1")]
    assert weight_once < weight_twice < weight_many < 2.2 + 0.001  # bounded by k1 + 1


def test_longer_documents_are_penalized() -> None:
    short = sparse_document_vector(["leave"], avg_length=10)
    long = sparse_document_vector(["leave"] + [f"x{i}" for i in range(40)], avg_length=10)

    assert (
        short.values[short.indices.index(term_index("leave"))]
        > long.values[long.indices.index(term_index("leave"))]
    )


def test_query_vector_uses_unique_terms_with_weight_one() -> None:
    vector = sparse_query_vector(["leave", "leave", "days"])

    assert len(vector.indices) == 2
    assert set(vector.values) == {1.0}


def test_empty_token_lists_give_empty_vectors() -> None:
    assert sparse_document_vector([]).is_empty
    assert sparse_query_vector([]).is_empty


# ---------------------------------------------------------------- activation


def make_version(
    number: int,
    *,
    start: date | None,
    end: date | None = None,
    status: VersionStatus = VersionStatus.CHUNKED,
    version_id: UUID | None = None,
) -> DocumentVersion:
    return DocumentVersion(
        id=version_id or uuid4(),
        document_id=UUID(int=7),
        version_number=number,
        status=status,
        checksum="c" * 64,
        filename="a.md",
        size_bytes=1,
        metadata=DocumentMetadata(
            title="Leave",
            doc_type=DocType.POLICY,
            department="HR",
            access_level=AccessLevel.ALL_EMPLOYEES,
            effective_from=start,
            effective_to=end,
        ),
        created_at=datetime(2026, 1, 1, tzinfo=UTC),
    )


def test_first_version_without_a_date_starts_today() -> None:
    plan = plan_activation(make_version(1, start=None), [], TODAY)

    assert plan.activated.status is VersionStatus.ACTIVE
    assert plan.activated.metadata.effective_from == TODAY
    assert plan.changed_others == ()


def test_new_version_closes_the_previous_window_the_day_before() -> None:
    old = make_version(1, start=date(2025, 1, 1), status=VersionStatus.ACTIVE)
    new = make_version(2, start=date(2026, 1, 1))

    plan = plan_activation(new, [old], TODAY)

    (changed,) = plan.changed_others
    assert changed.metadata.effective_to == date(2025, 12, 31)
    assert changed.status is VersionStatus.SUPERSEDED  # that window is already over


def test_future_version_keeps_the_current_one_active_until_it_starts() -> None:
    old = make_version(1, start=date(2026, 1, 1), status=VersionStatus.ACTIVE)
    new = make_version(2, start=date(2027, 1, 1))

    plan = plan_activation(new, [old], TODAY)

    (changed,) = plan.changed_others
    assert changed.status is VersionStatus.ACTIVE
    assert changed.metadata.effective_to == date(2026, 12, 31)


def test_immediately_effective_version_supersedes_the_open_ended_one() -> None:
    old = make_version(1, start=date(2026, 1, 1), status=VersionStatus.ACTIVE)

    plan = plan_activation(make_version(2, start=None), [old], TODAY)

    (changed,) = plan.changed_others
    assert changed.metadata.effective_to == date(2026, 11, 16)
    assert changed.status is VersionStatus.SUPERSEDED


def test_an_earlier_window_already_ending_sooner_is_left_alone() -> None:
    old = make_version(
        1, start=date(2025, 1, 1), end=date(2025, 6, 30), status=VersionStatus.SUPERSEDED
    )

    plan = plan_activation(make_version(2, start=date(2026, 1, 1)), [old], TODAY)

    assert plan.changed_others == ()


def test_a_version_that_starts_before_the_existing_one_replaces_it_completely() -> None:
    existing = make_version(2, start=date(2026, 1, 1), status=VersionStatus.ACTIVE)

    plan = plan_activation(make_version(3, start=date(2025, 6, 1)), [existing], TODAY)

    (changed,) = plan.changed_others
    assert changed.status is VersionStatus.SUPERSEDED


def test_reactivating_the_same_version_changes_nothing_else() -> None:
    current = make_version(2, start=date(2026, 1, 1), status=VersionStatus.ACTIVE)

    plan = plan_activation(current, [current], TODAY)

    assert plan.changed_others == ()
    assert plan.activated.metadata.effective_from == date(2026, 1, 1)
