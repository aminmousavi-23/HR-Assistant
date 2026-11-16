import pytest

from hr_assistant.bootstrap.calibrate_tokens import repeat_to_words, safe_words_per_chunk


def test_repeat_to_words_cycles_through_the_text() -> None:
    assert repeat_to_words("a b c", 7) == "a b c a b c a"


def test_repeat_to_words_rejects_empty_text() -> None:
    with pytest.raises(ValueError, match="empty"):
        repeat_to_words("  ", 5)


def test_safe_words_per_chunk_applies_the_margin() -> None:
    # 2048 tokens * 0.8 margin / 2 tokens-per-word = 819 words
    assert safe_words_per_chunk(2.0, 2048) == 819
