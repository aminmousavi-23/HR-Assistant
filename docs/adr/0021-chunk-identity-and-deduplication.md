# ADR-21: Chunk identity, content hashes and deduplication

- Status: Accepted (refines ADR-008)
- Date: 2026-11-17

## Context

Re-indexing must be cheap and idempotent: re-running ingestion for a version must not create new ids, and an unchanged paragraph in a new document version should not be embedded again.

## Decision

`content_hash` = SHA-256 of the normalized chunk text (independent of version and position). `chunk_id` = UUIDv5 of (version id, ordinal, content hash), so ids are stable for one version and different across versions. Embeddings will be cached by content hash (Step 6). File-level dedup uses the SHA-256 of the raw bytes: the same file under another document key is rejected, the same file as the latest version of the same document is reported as unchanged. Exact duplicate chunks inside one version are dropped. Near-duplicate detection (MinHash or embedding similarity) moves to Step 6, where embeddings exist.

## Alternatives considered

- chunk_id = content hash only: identical text in two documents would collide.
- Random UUIDs: every re-run would create new ids and orphan index entries.
- SimHash on whole documents now: weaker than embedding similarity, which we get for free in Step 6.

## Consequences

FR-4 is met in two stages: exact now, near-duplicate in Step 6. A changed normalizer or chunker version changes hashes and ids, which is exactly the signal to re-index.
