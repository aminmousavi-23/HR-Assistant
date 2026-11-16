import pytest

from hr_assistant.domain.text import NORMALIZER_VERSION, normalize_text

ZWNJ = "\u200c"


def test_version_is_exposed() -> None:
    assert NORMALIZER_VERSION


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("كتاب", "کتاب"),  # Arabic Kaf -> Persian Keheh
        ("علي", "علی"),  # Arabic Yeh -> Persian Yeh
        ("موسى", "موسی"),  # Alef Maksura -> Persian Yeh
        ("مؤسسه", "مؤسسه"),  # hamza on waw is kept on purpose
        ("أحمد إسلام", "احمد اسلام"),  # hamza-alef variants -> alef
        ("آموزش", "آموزش"),  # alef with madda is a distinct Persian letter
    ],
)
def test_arabic_letter_variants_become_persian(raw: str, expected: str) -> None:
    assert normalize_text(raw) == expected


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("۱۲۳", "123"),  # Persian digits
        ("١٢٣", "123"),  # Arabic-Indic digits
        ("۱۲٬۵۰۰٬۰۰۰ تومان", "12500000 تومان"),  # Persian thousands separator
        ("12,500,000", "12500000"),
        ("1,5", "1,5"),  # not a thousands separator
        ("۳٫۵", "3.5"),  # Persian decimal separator
    ],
)
def test_digits_and_numbers(raw: str, expected: str) -> None:
    assert normalize_text(raw) == expected


def test_diacritics_and_tatweel_are_removed() -> None:
    assert normalize_text("مَرخَصی") == "مرخصی"
    assert normalize_text("ســلام") == "سلام"


def test_bidi_and_invisible_characters_are_removed() -> None:
    assert normalize_text("\u200fسلام\u200e\ufeff") == "سلام"
    assert normalize_text("a\u00adb\u200bc") == "abc"


def test_arabic_presentation_forms_are_repaired() -> None:
    assert normalize_text("\ufefb") == "لا"  # lam-alef ligature as extracted from some PDFs


def test_punctuation_is_unified() -> None:
    assert normalize_text("سلام،دنیا؟") == "سلام,دنیا?"
    assert normalize_text("«سلام» و “hello”") == '"سلام" و "hello"'
    assert normalize_text("it’s") == "it's"


def test_whitespace_is_cleaned_but_paragraphs_survive() -> None:
    assert normalize_text("a\u00a0 b\t c") == "a b c"
    assert normalize_text("a  \n  b") == "a\nb"
    assert normalize_text("a\r\n\r\n\r\n\r\nb") == "a\n\nb"


class TestZwnj:
    def test_spaced_verb_prefix_gets_zwnj(self) -> None:
        assert normalize_text("نمی شود") == f"نمی{ZWNJ}شود"
        assert normalize_text("می کنم") == f"می{ZWNJ}کنم"

    def test_prefix_inside_a_word_is_not_touched(self) -> None:
        assert normalize_text("اسمی خوب") == "اسمی خوب"

    def test_spaced_plural_suffix_gets_zwnj(self) -> None:
        assert normalize_text("کتاب ها") == f"کتاب{ZWNJ}ها"
        assert normalize_text("این ها") == f"این{ZWNJ}ها"

    def test_suffix_is_only_joined_when_it_is_a_whole_word(self) -> None:
        assert normalize_text("کتاب هاشمی") == "کتاب هاشمی"

    def test_repeated_zwnj_collapse(self) -> None:
        assert normalize_text(f"می{ZWNJ}{ZWNJ}شود") == f"می{ZWNJ}شود"

    def test_zwnj_next_to_space_or_non_persian_is_removed(self) -> None:
        assert normalize_text(f"سلام{ZWNJ} دنیا") == "سلام دنیا"
        assert normalize_text(f"{ZWNJ}سلام") == "سلام"
        assert normalize_text(f"سلام{ZWNJ}abc") == "سلامabc"
        assert normalize_text(f"1{ZWNJ}2") == "12"


@pytest.mark.parametrize(
    "raw",
    [
        "نمی شود كتاب ها را ۱۲٬۵۰۰ تومان بخواند؟",
        f"مَرخَصی{ZWNJ}{ZWNJ} استحقاقی،\u200f  ۲۶ روز\n\n\n\nاست.",
        "The employee’s e-mail,  «test» ",
        "\ufefb \u0640 ﻣﺮﺧﺼﯽ",
        "",
        "   ",
    ],
)
def test_normalization_is_idempotent(raw: str) -> None:
    once = normalize_text(raw)

    assert normalize_text(once) == once


def test_already_normal_text_is_unchanged() -> None:
    text = f"کارکنان می{ZWNJ}توانند ۲۶ روز مرخصی بگیرند".replace("۲۶", "26")

    assert normalize_text(text) == text
