# ADR-22: Index profile, versioned collections and a live alias

- Status: Accepted (refines ADR-008)
- Date: 2026-11-17

## Context

ADR-008 wanted one collection per combination of embedding setup so models can be compared and re-indexing needs no downtime. Details were open: what exactly is in the combination, and how do readers find the right collection.

## Decision

An `IndexProfile` is (embedding model, dimensions, normalizer version, tokenizer version); its fingerprint names the collection (`hr_chunks_<model>_d<dim>_<hash>`). The chunker version is deliberately NOT part of the profile: it decides which chunks exist (stored in PostgreSQL and rebuilt by re-processing), not what a vector means. All reads and writes use the alias `hr_chunks_live`. Indexing a new version requires the live collection to match the current profile, otherwise it stops with a message to run `reindex`. `reindex` builds the new collection from the stored chunks, then switches the alias in one atomic call; the old collection can be kept for rollback or dropped.

## Alternatives considered

- One collection overwritten in place: no comparison, no rollback, a half-filled index is live.
- Putting the chunker version in the profile: two chunker settings would need two collections even though vectors are comparable.
- Resolving the collection name from the profile at query time: a settings change would silently point searches at an empty collection.

## Consequences

Changing the embedding model is a three step operation: change settings, run `reindex`, done. Every payload also carries `normalizer_version` and `chunker_version` for diagnostics. Embeddings are cached in PostgreSQL by (model, SHA-256 of the exact embedded text), so unchanged text is never embedded twice.
