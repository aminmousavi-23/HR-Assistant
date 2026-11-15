# ADR-008: Embedding choice and versioned indexes

- Status: Accepted
- Date: 2026-11-15

## Context

We must compare embeddinggemma and bge-m3 on a Persian golden set and re-index safely.

## Decision

embeddinggemma is the default and bge-m3 the challenger. Every combination of (embedding model, dimension, normalizer version, chunker version) gets its own Qdrant collection named with an `index_version`. Query and document prefixes are handled inside the embedder adapter.

## Alternatives considered

- One shared collection overwritten on change: no A/B comparison and no rollback.

## Consequences

More disk usage during comparisons; blue/green re-indexing becomes trivial.
