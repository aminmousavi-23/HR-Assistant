from hr_assistant.domain.text import (
    NORMALIZER_VERSION,
    TOKENIZER_VERSION,
    Language,
    analyze_text,
    tokenize,
)


def test_analysis_is_consistent_with_the_building_blocks() -> None:
    text = "کارمند نمی تواند ۲۶ روز مرخصی بگیرد"

    analysis = analyze_text(text)

    assert analysis.tokens == tuple(tokenize(text))
    assert analysis.language is Language.FA
    assert "26" in analysis.normalized


def test_query_and_document_spellings_produce_identical_analysis_tokens() -> None:
    document = "کارکنان می‌توانند مرخصی بگیرند"  # written with ZWNJ
    query = "کارکنان می توانند مرخصی بگیرند"  # typed with a space

    assert analyze_text(document).tokens == analyze_text(query).tokens


def test_analysis_carries_versions_for_stale_index_detection() -> None:
    analysis = analyze_text("hello")

    assert analysis.normalizer_version == NORMALIZER_VERSION
    assert analysis.tokenizer_version == TOKENIZER_VERSION
