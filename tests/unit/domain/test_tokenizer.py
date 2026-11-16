import pytest

from hr_assistant.domain.text import tokenize

ZWNJ = "\u200c"


def test_basic_persian_sentence_drops_only_function_words() -> None:
    assert tokenize("مرخصی استحقاقی چند روز است؟") == ["مرخصی", "استحقاقی", "چند", "روز"]


@pytest.mark.parametrize(
    "text",
    [f"می{ZWNJ}شود", "می شود", "می\u200c\u200cشود"],
)
def test_spelling_variants_of_a_verb_give_identical_tokens(text: str) -> None:
    assert tokenize(text) == ["شود"]


def test_negation_is_never_dropped() -> None:
    assert tokenize("نمی شود") == tokenize(f"نمی{ZWNJ}شود") == ["نمی", "شود"]
    assert "نیست" in tokenize("این مرخصی مجاز نیست")


def test_words_that_change_rules_are_searchable() -> None:
    assert tokenize("مرخصی بدون حقوق") == ["مرخصی", "بدون", "حقوق"]
    assert tokenize("حداقل و حداکثر") == ["حداقل", "حداکثر"]


def test_plural_suffix_variants_match() -> None:
    assert tokenize("کتاب ها") == tokenize(f"کتاب{ZWNJ}ها") == ["کتاب"]


def test_arabic_and_persian_spellings_give_the_same_tokens() -> None:
    assert tokenize("كتاب علي") == tokenize("کتاب علی") == ["کتاب", "علی"]


def test_numbers_are_unified_across_digit_systems() -> None:
    assert tokenize("۲۶ روز") == tokenize("26 روز") == tokenize("٢٦ روز") == ["26", "روز"]
    assert tokenize("12,500,000 تومان") == ["12500000", "تومان"]
    assert tokenize("3.5 درصد") == ["3.5", "درصد"]


def test_mixed_persian_and_english() -> None:
    tokens = tokenize("Annual leave: 21 days / مرخصی ۲۱ روز")

    assert tokens == ["annual", "leave", "21", "days", "مرخصی", "21", "روز"]


def test_english_keeps_internal_punctuation_and_lowercases() -> None:
    assert tokenize("The Employee's E-Mail") == ["employee's", "e-mail"]


def test_single_letters_are_dropped_but_single_digits_are_kept() -> None:
    assert tokenize("a 5 ب") == ["5"]


def test_stopwords_can_be_kept() -> None:
    assert "است" in tokenize("این است", drop_stopwords=False)


def test_empty_and_punctuation_only_text() -> None:
    assert tokenize("") == []
    assert tokenize("؟! ... ،") == []
