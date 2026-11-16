"""Tokenization for keyword (BM25) retrieval.

Persian-aware rules:
- Tokens are runs of Persian letters, so a ZWNJ splits a word: "کتاب‌ها" -> "کتاب", "ها".
  The normalizer turns "کتاب ها" into the ZWNJ form, so both spellings give the same tokens.
- Latin words and numbers: lowercase, internal . ' - _ are kept ("e-mail", "12.5").
- Tokens are not stemmed. Stemming is evaluated later with real retrieval metrics (ADR-019).

Known limitation: a verb written without ZWNJ or space ("میشود") stays one token.
"""

import re

from hr_assistant.domain.text.normalizer import PERSIAN_LETTERS, normalize_text
from hr_assistant.domain.text.stopwords import STOPWORDS

TOKENIZER_VERSION = "fa-en-1"

_TOKEN = re.compile(rf"[{PERSIAN_LETTERS}]+|[a-z0-9]+(?:['._-][a-z0-9]+)*")


def tokenize(text: str, *, drop_stopwords: bool = True) -> list[str]:
    """Normalize `text` and split it into search tokens.

    Use the same arguments at ingestion and at query time.
    """
    normalized = normalize_text(text).casefold()
    return tokens_from_normalized(normalized, drop_stopwords=drop_stopwords)


def tokens_from_normalized(normalized: str, *, drop_stopwords: bool = True) -> list[str]:
    """Tokenize text that is already normalized and casefolded (avoids normalizing twice)."""
    tokens = [token for token in _TOKEN.findall(normalized) if _is_useful(token)]
    if drop_stopwords:
        tokens = [token for token in tokens if token not in STOPWORDS]
    return tokens


def _is_useful(token: str) -> bool:
    # Single letters are noise, but single digits matter ("5 روز").
    return len(token) >= 2 or token.isdigit()
