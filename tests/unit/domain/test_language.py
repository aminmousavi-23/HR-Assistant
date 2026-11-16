import pytest

from hr_assistant.domain.text import Language, detect_language


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("کارکنان حق مرخصی دارند", Language.FA),
        ("Employees are entitled to annual leave", Language.EN),
        ("مرخصی annual leave", Language.MIXED),
        ("قانون کار (Labor Law) ۱۴۰۳", Language.MIXED),
        ("12345 !!!", Language.UNKNOWN),
        ("", Language.UNKNOWN),
        ("مرخصی استحقاقی ۲۶ روز is OK", Language.FA),
    ],
)
def test_detect_language(text: str, expected: Language) -> None:
    assert detect_language(text) is expected
