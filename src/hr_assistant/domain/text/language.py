import re
from enum import StrEnum

_ARABIC_SCRIPT_LETTER = re.compile("[\u0621-\u064a\u066e-\u06d3\u06fa-\u06ff\u0750-\u077f]")
_LATIN_LETTER = re.compile("[A-Za-z]")


class Language(StrEnum):
    FA = "fa"  # Persian (any Arabic-script text is treated as Persian in this corpus)
    EN = "en"
    MIXED = "mixed"
    UNKNOWN = "unknown"


def detect_language(text: str, *, threshold: float = 0.7) -> Language:
    """Classify text by the share of Arabic-script versus Latin letters.

    The corpus contains only Persian and English, so a script-based check is enough, instant,
    and dependency-free. `MIXED` means neither script reaches `threshold` of the letters.
    """
    arabic = len(_ARABIC_SCRIPT_LETTER.findall(text))
    latin = len(_LATIN_LETTER.findall(text))
    total = arabic + latin
    if total == 0:
        return Language.UNKNOWN
    if arabic / total >= threshold:
        return Language.FA
    if latin / total >= threshold:
        return Language.EN
    return Language.MIXED
