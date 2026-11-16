# ADR-009: Persian-aware sparse retrieval

- Status: Accepted (spike in Step 6); the tokenization library choice is superseded by [ADR-019](0019-pure-python-persian-text-pipeline.md)
- Date: 2026-11-15

## Context

BM25 quality depends on tokenization, and Persian needs normalization, ZWNJ handling and light stemming.

## Decision

Tokenization and normalization run in the application (Hazm plus project rules). Sparse vectors are built from the tokens and stored in Qdrant with the IDF modifier.

## Alternatives considered

- Qdrant native BM25 full-text: attractive, but Persian tokenizer behavior must be verified first.
- Elasticsearch analyzers: see ADR-004.

## Consequences

The same normalizer version is used at ingestion and query time and is stored in chunk metadata.
