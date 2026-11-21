from uuid import UUID, uuid4

import pytest

from hr_assistant.domain.documents import (
    Block,
    BlockKind,
    ChunkingConfig,
    ParsedDocument,
    chunk_document,
)

VERSION = UUID("11111111-1111-1111-1111-111111111111")


def words(prefix: str, count: int) -> str:
    return " ".join(f"{prefix}{i}" for i in range(count))


def doc(*blocks: Block) -> ParsedDocument:
    return ParsedDocument(blocks=tuple(blocks), parser_name="test")


def heading(text: str, level: int = 1) -> Block:
    return Block(BlockKind.HEADING, text, level)


def para(text: str, page: int | None = None) -> Block:
    return Block(BlockKind.PARAGRAPH, text, page=page)


SMALL = ChunkingConfig(target_words=20, max_words=30, overlap_words=5, min_words=5)


def test_empty_document_has_no_chunks() -> None:
    assert chunk_document(doc(), version_id=VERSION).chunks == ()


def test_headings_define_section_path_and_never_mix_sections() -> None:
    result = chunk_document(
        doc(
            heading("سیاست مرخصی"),
            para("متن مقدمه"),
            heading("مرخصی استحقاقی", 2),
            para("بیست و شش روز"),
            heading("مرخصی بدون حقوق", 2),
            para("حداکثر سی روز"),
        ),
        version_id=VERSION,
    )

    paths = [chunk.section_path for chunk in result.chunks]
    assert paths == [
        ("سیاست مرخصی",),
        ("سیاست مرخصی", "مرخصی استحقاقی"),
        ("سیاست مرخصی", "مرخصی بدون حقوق"),
    ]


def test_content_before_any_heading_has_empty_path() -> None:
    result = chunk_document(doc(para("hello world")), version_id=VERSION)

    assert result.chunks[0].section_path == ()


def test_blocks_are_packed_up_to_the_target_size() -> None:
    result = chunk_document(
        doc(para(words("a", 10)), para(words("b", 8)), para(words("c", 10))),
        version_id=VERSION,
        config=SMALL,
    )

    assert len(result.chunks) == 2
    assert result.chunks[0].text.split()[-1] == "b7"


def test_no_chunk_exceeds_the_maximum_plus_overlap() -> None:
    result = chunk_document(doc(para(words("w", 200))), version_id=VERSION, config=SMALL)

    assert all(chunk.word_count <= SMALL.max_words + SMALL.overlap_words for chunk in result.chunks)
    assert len(result.chunks) > 5


def test_long_paragraph_is_split_at_sentence_boundaries() -> None:
    text = " ".join(f"{words('s' + str(i), 12)}." for i in range(6))

    result = chunk_document(doc(para(text)), version_id=VERSION, config=SMALL)

    assert all(chunk.text.endswith(".") for chunk in result.chunks)
    assert len(result.chunks) >= 3


def test_consecutive_chunks_in_a_section_overlap() -> None:
    result = chunk_document(
        doc(para(words("a", 18)), para(words("b", 18))), version_id=VERSION, config=SMALL
    )

    first, second = result.chunks
    assert second.text.split()[:5] == first.text.split()[-5:]


def test_there_is_no_overlap_across_sections() -> None:
    result = chunk_document(
        doc(heading("A"), para(words("a", 18)), heading("B"), para(words("b", 18))),
        version_id=VERSION,
        config=SMALL,
    )

    assert result.chunks[1].text.split()[0] == "b0"


def test_tiny_trailing_piece_is_merged_into_the_previous_chunk() -> None:
    result = chunk_document(
        doc(para(words("a", 18)), para(words("b", 3))), version_id=VERSION, config=SMALL
    )

    assert len(result.chunks) == 1
    assert result.chunks[0].text.split()[-1] == "b2"


def test_table_is_split_by_rows_and_repeats_its_header() -> None:
    rows = ["نوع | مدت"] + [f"{words('r', 4)}{i} | {i}" for i in range(12)]
    table = Block(BlockKind.TABLE, "\n".join(rows))

    result = chunk_document(doc(table), version_id=VERSION, config=SMALL)

    assert len(result.chunks) > 1
    assert all(chunk.text.startswith("نوع | مدت") for chunk in result.chunks)


def test_exact_duplicate_chunks_are_dropped() -> None:
    footer = para("Confidential - HR department footer text")
    result = chunk_document(
        doc(heading("A"), footer, heading("B"), footer, heading("C"), para("unique")),
        version_id=VERSION,
    )

    assert result.duplicates_dropped == 1
    assert len(result.chunks) == 2
    assert [chunk.ordinal for chunk in result.chunks] == [0, 1]


def test_page_range_is_tracked() -> None:
    result = chunk_document(
        doc(para(words("a", 10), page=3), para(words("b", 8), page=4)),
        version_id=VERSION,
        config=SMALL,
    )

    assert (result.chunks[0].page_start, result.chunks[0].page_end) == (3, 4)


def test_text_is_kept_original_and_normalized_text_is_normalized() -> None:
    result = chunk_document(doc(para("مرخصی ۲۶ روز كاري")), version_id=VERSION)

    chunk = result.chunks[0]
    assert chunk.text == "مرخصی ۲۶ روز كاري"
    assert chunk.normalized_text == "مرخصی 26 روز کاری"


def test_ids_are_deterministic_and_depend_on_the_version() -> None:
    parsed = doc(heading("A"), para("alpha beta"), heading("B"), para("gamma delta"))

    first = chunk_document(parsed, version_id=VERSION)
    again = chunk_document(parsed, version_id=VERSION)
    other = chunk_document(parsed, version_id=uuid4())

    assert [c.id for c in first.chunks] == [c.id for c in again.chunks]
    assert [c.id for c in first.chunks] != [c.id for c in other.chunks]
    # content hashes are version independent: embeddings can be reused across versions
    assert [c.content_hash for c in first.chunks] == [c.content_hash for c in other.chunks]


def test_language_is_detected_per_chunk() -> None:
    result = chunk_document(
        doc(heading("A"), para("کارکنان حق مرخصی دارند"), heading("B"), para("Annual leave")),
        version_id=VERSION,
    )

    assert [c.language.value for c in result.chunks] == ["fa", "en"]


def test_config_signature_changes_with_settings() -> None:
    assert ChunkingConfig().signature != SMALL.signature


@pytest.mark.parametrize(
    "kwargs",
    [
        {"target_words": 10, "max_words": 5},
        {"min_words": 0},
        {"overlap_words": 500},
    ],
)
def test_invalid_config_is_rejected(kwargs: dict[str, int]) -> None:
    with pytest.raises(ValueError, match="require"):
        ChunkingConfig(**kwargs)
