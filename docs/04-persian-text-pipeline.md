# 04 - Persian Text Pipeline

Code: `src/hr_assistant/domain/text/` (pure Python). Decision: ADR-019.

## One entry point

```python
from hr_assistant.domain.text import analyze_text

analysis = analyze_text("کارمند نمی شود ۲۶ روز مرخصی بگیرد")
analysis.normalized  # text for embeddings and indexing
analysis.tokens  # tokens for keyword (BM25) search
analysis.language  # Language.FA / EN / MIXED / UNKNOWN
analysis.normalizer_version  # store with every chunk to detect stale indexes
```

Documents (at ingestion) and queries (at search time) MUST both go through `analyze_text`.
Original text is kept for display and citations; normalized text is only for indexing.

## Normalization rules (NORMALIZER_VERSION = "fa-en-1")

| Rule | Example |
|---|---|
| Unicode NFKC (repairs Arabic presentation forms from PDFs) | ﻻ -> لا |
| Arabic letters to Persian | ي ى -> ی ; ك -> ک ; ة ۀ ہ ھ -> ه |
| Hamza-alef variants to alef (آ is kept) | أ إ ٱ -> ا |
| Remove diacritics, tatweel, bidi marks, zero-width characters (except ZWNJ) | مَرخَصی -> مرخصی |
| Persian and Arabic-Indic digits to ASCII | ۲۶ ٢٦ -> 26 |
| Thousands separators removed | ۱۲٬۵۰۰ -> 12500 |
| Persian punctuation to ASCII | ، ؟ ؛ -> , ? ; |
| Quotes and dashes unified | « » “ ” -> " ; – — -> - |
| Whitespace cleanup, paragraphs preserved | 3+ newlines -> 2 |
| ZWNJ kept only between two Persian letters; repeated ZWNJ collapsed | |
| Spaced verb prefix gets ZWNJ | نمی شود -> نمی‌شود |
| Spaced plural/comparative suffix gets ZWNJ | کتاب ها -> کتاب‌ها |

Deliberately NOT done: mapping ؤ and ئ (they appear in real Persian words), stemming, spelling
correction.

## Tokenization (TOKENIZER_VERSION = "fa-en-1")

- A token is a run of Persian letters, or a Latin/digit word (`e-mail`, `12.5`, `employee's` stay whole).
- ZWNJ splits a word, so `کتاب‌ها`, `کتاب ها` and the normalized form give identical tokens.
- Latin text is lowercased. Single letters are dropped; single digits are kept.
- Small stopword lists (function words only). Words that change HR rules are never stopwords:
  `نمی`, `نیست`, `بدون`, `حداقل`, `حداکثر`, `هر`.
- Known limitation: `میشود` (no ZWNJ, no space) stays one token. The golden set measures its impact.

## Language detection

Share of Arabic-script versus Latin letters: `FA` and `EN` need at least 70% of the letters, otherwise
`MIXED`; no letters means `UNKNOWN`. Used as chunk metadata and later for query handling.

## Calibrating chunk size (do this before Step 5)

Persian needs more tokens per word than English, and embeddinggemma accepts at most 2048 tokens.
Measure the real numbers on your machine (Ollama must be running):

```powershell
uv run python -m hr_assistant.bootstrap.calibrate_tokens
```

It sends growing samples to `/api/embed` with `truncate=false` (an oversized input becomes an error
instead of being silently cut) and prints tokens per word and the number of words that fit with a
safety margin. Step 5 chooses chunk sizes from this output.

## Changing a rule

1. Change the code and add a test that fails without the change.
2. Bump `NORMALIZER_VERSION` (or `TOKENIZER_VERSION`).
3. Re-index (ADR-008): chunks carry the version they were built with.
