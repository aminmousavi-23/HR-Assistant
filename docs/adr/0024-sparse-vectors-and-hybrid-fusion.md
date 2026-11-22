# ADR-24: Sparse keyword vectors and reciprocal rank fusion in Qdrant

- Status: Accepted (supersedes the open question in ADR-009; Qdrant native BM25 still to be compared in Step 8)
- Date: 2026-11-17

## Context

Hybrid retrieval needs a keyword signal that understands Persian tokens. ADR-009 left open whether to use Qdrant's native BM25 or our own tokenization.

## Decision

Documents get a sparse vector from our own tokenizer (section titles plus body): a stable 32-bit hash per token and the BM25 term-frequency weight with length normalization. The collection's sparse vector uses Qdrant's IDF modifier, so collection-wide IDF is applied at query time. Queries get weight 1 per unique token. Dense and sparse candidates (40 each) are fused with reciprocal rank fusion in a single Query API call, with the access filter repeated inside each sub-query.

## Alternatives considered

- Qdrant native BM25 full-text index: promising, but its Persian tokenization is unverified; compared in Step 8 with the golden set.
- Elasticsearch analyzers: see ADR-004.
- Weighted score fusion: needs tuning per query type; RRF needs none.

## Consequences

Token hashing can collide (2^32 space; negligible for this corpus). Changing the tokenizer requires re-indexing, which the profile's tokenizer version enforces.
