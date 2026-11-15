# ADR-004: Qdrant for dense and sparse vectors with payload filters

- Status: Accepted
- Date: 2026-11-15

## Context

Hybrid retrieval with metadata and ACL filtering on a small, memory-constrained machine.

## Decision

Qdrant stores dense and sparse vectors per chunk with a rich payload. Hybrid search uses the Query API with prefetch and RRF fusion. Qdrant 1.20 (Oct 2026) also offers BM25 on a full-text index.

## Alternatives considered

- pgvector plus PostgreSQL full-text search: weak Persian FTS and manual hybrid fusion.
- Elasticsearch/OpenSearch: best Persian analyzer and familiar, but JVM memory cost (~2-4 GB). Kept as a possible `ChunkIndex` adapter.
- Chroma/FAISS: weak production-grade filtering and persistence.

## Consequences

One engine for dense, sparse and filters. Access to the index goes through a `ChunkIndex` port.
