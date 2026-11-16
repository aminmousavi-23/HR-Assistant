"""Deterministic, idempotent text normalization for Persian and English HR documents.

The same function MUST be used at ingestion time and at query time (requirement FR-2).
Whenever a rule changes, bump NORMALIZER_VERSION: indexes built with the old version are then
detected as stale and re-indexed (see ADR-008).

Normalization is for indexing and embedding only. Original text is kept for display and citations.
"""

import re
import unicodedata

NORMALIZER_VERSION = "fa-en-1"

ZWNJ = "\u200c"  # zero-width non-joiner (نیم‌فاصله)

# Persian/Arabic-script letters (after normalization): hamza..ghayn, feh..yeh,
# alef wasla..yeh barree, and the extensions at U+06FA-U+06FF.
PERSIAN_LETTERS = "\u0621-\u063a\u0641-\u064a\u0671-\u06d3\u06fa-\u06ff"

_DIACRITICS = re.compile("[\u064b-\u065f\u0670\u06d6-\u06dc\u06df-\u06e4\u06e7\u06e8\u06ea-\u06ed]")
_CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]")
_HORIZONTAL_SPACE = re.compile(r"[^\S\n]+")
_SPACES_AROUND_NEWLINE = re.compile(r" *\n *")
_BLANK_LINES = re.compile(r"\n{3,}")
_ZWNJ_RUN = re.compile(f"{ZWNJ}{{2,}}")
_ZWNJ_NOT_BETWEEN_LETTERS = re.compile(
    f"(?<![{PERSIAN_LETTERS}]){ZWNJ}|{ZWNJ}(?![{PERSIAN_LETTERS}])"
)
# "می شود" / "نمی شود" -> "می‌شود" / "نمی‌شود"
_VERB_PREFIX = re.compile(rf"(?<!\w)(ن?می) +(?=[{PERSIAN_LETTERS}])")
# "کتاب ها" -> "کتاب‌ها", "بیش تر" -> "بیش‌تر"
_PLURAL_SUFFIX = re.compile(
    rf"(?<=[{PERSIAN_LETTERS}]) +(ها|های|هایی|ترین|تر)(?![{PERSIAN_LETTERS}])"
)
# "12,500,000" -> "12500000" (only a comma followed by exactly three digits)
_THOUSANDS_SEPARATOR = re.compile(r"(?<=\d),(?=\d{3}(?!\d))")

_REMOVED_CHARS = (
    "\u0640"  # tatweel (kashida)
    "\u200b\u200d\u2060\ufeff\u00ad"  # zero-width space, ZWJ, word joiner, BOM, soft hyphen
    "\u200e\u200f"  # LRM, RLM
    "\u202a\u202b\u202c\u202d\u202e"  # bidi embeddings and overrides
    "\u2066\u2067\u2068\u2069"  # bidi isolates
)

_CHAR_MAP: dict[str, str] = {
    # Arabic letters -> their Persian forms
    "\u064a": "\u06cc",  # ي -> ی
    "\u0649": "\u06cc",  # ى -> ی
    "\u06d0": "\u06cc",  # ې -> ی
    "\u0643": "\u06a9",  # ك -> ک
    "\u06aa": "\u06a9",  # ڪ -> ک
    "\u0629": "\u0647",  # ة -> ه
    "\u06c0": "\u0647",  # ۀ -> ه
    "\u06c1": "\u0647",  # ہ -> ه
    "\u06be": "\u0647",  # ھ -> ه
    # Hamza-carrying alef variants -> plain alef (آ is kept: it is a distinct Persian letter)
    "\u0623": "\u0627",
    "\u0625": "\u0627",
    "\u0671": "\u0627",
    # Punctuation
    "\u060c": ",",
    "\u061b": ";",
    "\u061f": "?",
    "\u066a": "%",
    "\u066b": ".",
    "\u066c": ",",
    "\u201c": '"',
    "\u201d": '"',
    "\u201e": '"',
    "\u00ab": '"',
    "\u00bb": '"',
    "\u2018": "'",
    "\u2019": "'",
    "\u201a": "'",
    "\u2013": "-",
    "\u2014": "-",
    "\u2012": "-",
    "\u2212": "-",
}
# Persian (U+06F0..) and Arabic-Indic (U+0660..) digits -> ASCII digits
for _i in range(10):
    _CHAR_MAP[chr(0x06F0 + _i)] = str(_i)
    _CHAR_MAP[chr(0x0660 + _i)] = str(_i)

_TRANSLATION = str.maketrans(_CHAR_MAP | dict.fromkeys(_REMOVED_CHARS))


def normalize_text(text: str) -> str:
    """Return the canonical form of `text` used for indexing, embedding and searching.

    Steps: Unicode NFKC (also repairs Arabic presentation forms from PDFs), removal of
    diacritics/tatweel/invisible bidi marks, Arabic->Persian letters, digits and punctuation to
    ASCII, whitespace cleanup, ZWNJ cleanup, spacing of common affixes, thousands separators.
    """
    text = unicodedata.normalize("NFKC", text)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = _DIACRITICS.sub("", text)
    text = text.translate(_TRANSLATION)
    text = _CONTROL_CHARS.sub("", text)

    text = _HORIZONTAL_SPACE.sub(" ", text)
    text = _SPACES_AROUND_NEWLINE.sub("\n", text)
    text = _BLANK_LINES.sub("\n\n", text)

    text = _ZWNJ_RUN.sub(ZWNJ, text)
    text = _ZWNJ_NOT_BETWEEN_LETTERS.sub("", text)
    text = _VERB_PREFIX.sub(rf"\1{ZWNJ}", text)
    text = _PLURAL_SUFFIX.sub(rf"{ZWNJ}\1", text)

    text = _THOUSANDS_SEPARATOR.sub("", text)
    return text.strip()
