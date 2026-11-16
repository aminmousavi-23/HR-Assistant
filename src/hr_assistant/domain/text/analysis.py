from dataclasses import dataclass

from hr_assistant.domain.text.language import Language, detect_language
from hr_assistant.domain.text.normalizer import NORMALIZER_VERSION, normalize_text
from hr_assistant.domain.text.tokenizer import TOKENIZER_VERSION, tokens_from_normalized


@dataclass(frozen=True, slots=True)
class TextAnalysis:
    """Everything derived from a piece of text, computed once, identically for documents
    and queries. Store the two version fields with indexed chunks to detect stale indexes."""

    normalized: str
    tokens: tuple[str, ...]
    language: Language
    normalizer_version: str = NORMALIZER_VERSION
    tokenizer_version: str = TOKENIZER_VERSION


def analyze_text(text: str) -> TextAnalysis:
    normalized = normalize_text(text)
    return TextAnalysis(
        normalized=normalized,
        tokens=tuple(tokens_from_normalized(normalized.casefold())),
        language=detect_language(normalized),
    )
