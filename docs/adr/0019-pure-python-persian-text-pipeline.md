# ADR-019: Pure-Python Persian text pipeline in the domain layer

- Status: Accepted (supersedes the tokenization part of ADR-009)
- Date: 2026-11-15

## Context

ADR-009 planned to use Hazm for normalization and tokenization. Checking Hazm 0.12.1 on
2026-11-15 shows 11 runtime dependencies, including gensim, spaCy, spacy-transformers,
scikit-learn, python-crfsuite and huggingface-hub. That is a heavy, fragile install on Windows
(older Hazm versions needed compiled components) and it would pull a large dependency tree into
the domain layer, which must stay free of third-party libraries. Normalization also has to be
identical at ingestion and query time and must be versioned, so we need full control of the rules.

## Decision

Implement normalization, tokenization, stopwords and language detection as pure Python
(`re`, `unicodedata`) in `hr_assistant.domain.text`, with explicit versions
(`NORMALIZER_VERSION`, `TOKENIZER_VERSION`). A single entry point, `analyze_text`, is used for
documents and queries. Stemming/lemmatization is not included; if retrieval metrics (Steps 7-8)
show a benefit, Hazm or another stemmer is added later as an optional adapter behind a port.

## Alternatives considered

- Hazm in the core path: heavy dependencies and Windows install risk, for rules we can state in
  about 100 lines.
- ParsiNorm and other small libraries: less maintained, and we still need our own versioned rules.
- Elasticsearch `persian` analyzer: strong, but see ADR-004 (memory cost).

## Consequences

- The rules are ours to maintain; they are covered by unit tests (idempotence, spelling variants).
- Known limitation: a verb typed without ZWNJ or space ("میشود") remains a single token. The golden
  set (Step 7) includes such variants so the impact is measured, not assumed.
- Changing any rule requires bumping the version and re-indexing (ADR-008).
