"""Persian/English text processing shared by ingestion and query (pure Python, no dependencies).

Single entry point: `analyze_text`. Lower-level pieces: `normalize_text`, `tokenize`,
`detect_language`.
"""

from hr_assistant.domain.text.analysis import TextAnalysis, analyze_text
from hr_assistant.domain.text.language import Language, detect_language
from hr_assistant.domain.text.normalizer import NORMALIZER_VERSION, normalize_text
from hr_assistant.domain.text.tokenizer import TOKENIZER_VERSION, tokenize

__all__ = [
    "NORMALIZER_VERSION",
    "TOKENIZER_VERSION",
    "Language",
    "TextAnalysis",
    "analyze_text",
    "detect_language",
    "normalize_text",
    "tokenize",
]
