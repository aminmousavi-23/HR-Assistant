# 06 - Indexing and Search

Code: `domain/indexing/`, `application/{chunk_index_builder.py,use_cases/*}`,
`infrastructure/{ollama/embedder.py,qdrant/,postgres/embedding_cache.py}`. Decisions: ADR-022, 023, 024.

## Flow

```mermaid
flowchart LR
  A[version: chunked] --> B[build embedding text: title > section + chunk text]
  B --> C{in embedding cache?}
  C -- yes --> E
  C -- no --> D[Ollama /api/embed, truncate=false]
  D --> E[dense vector + sparse BM25 vector]
  E --> F[upsert into live collection, status not yet active]
  F --> G[plan_activation: close previous validity window]
  G --> H[commit in PostgreSQL: version ACTIVE]
  H --> I[flip status and window in the index payload]
  I --> J[bump content epoch]
```

Indexing is queued automatically after chunking (`indexing.index_version` task). With the CLI you can
run every step inline.

## What is stored for each chunk in Qdrant

Dense vector (cosine), sparse vector (BM25 term weights, IDF applied by Qdrant), and a payload with the
text, section path, pages, document key/title/version, **access control** (`allowed_roles`,
`allowed_departments`, `*` = all departments), `status`, and the validity window as integers.
Chunk text is duplicated into the payload so search results need no extra database round trip;
PostgreSQL stays the source of truth and the index can be rebuilt from it at any time.

## Access control (ADR-010)

A chunk is visible only if all of these hold: `status = active`, the caller's role is in
`allowed_roles`, the caller's department (or `*`) is in `allowed_departments`, and today is inside the
validity window. The filter is applied inside the vector query (in both the dense and the sparse
sub-query). `SearchChunks` then re-checks every hit with the domain function `can_read`; a mismatch is
dropped and logged as an error. Departments are compared case-insensitively.

## Commands (PowerShell)

```powershell
# register, chunk AND index the sample corpus right here (Ollama must be running)
uv run python -m hr_assistant.bootstrap.ingest_cli samples/corpus/manifest.json --inline --index

uv run python -m hr_assistant.bootstrap.corpus_cli status
uv run python -m hr_assistant.bootstrap.corpus_cli search "مدت مرخصی استحقاقی" --role employee --department Sales
uv run python -m hr_assistant.bootstrap.corpus_cli search "ارزیابی عملکرد" --role employee      # no result
uv run python -m hr_assistant.bootstrap.corpus_cli search "ارزیابی عملکرد" --role manager       # found

# index versions that are chunked but not indexed (for example after Ollama was down)
uv run python -m hr_assistant.bootstrap.corpus_cli index

# switch to another embedding model: edit .env, then
#   HR_OLLAMA_EMBEDDING_MODEL=bge-m3 and HR_OLLAMA_EMBEDDING_DIMENSIONS=1024
uv run python -m hr_assistant.bootstrap.corpus_cli reindex            # add --drop-old to delete the old one

uv run python -m hr_assistant.bootstrap.corpus_cli delete leave-policy
```

Expected for the sample corpus: `leave-policy` v1 is `superseded` (window ends 2025-12-31), v2 is
`active` since 2026-01-01; searching "مرخصی استحقاقی" returns only v2 (26 days), never v1 (21 days).

## Failure behavior

| Failure | Result |
|---|---|
| Ollama down or model missing | version stays `chunked`, `error = "index: ..."`; run `corpus_cli index` again |
| Input longer than the model context | error from Ollama (`truncate=false`), nothing is silently cut |
| Wrong vector size | `EmbeddingError`, nothing is written |
| Live collection built with another embedding setup | indexing refuses and tells you to run `reindex` |
| Crash between database commit and payload update | re-run indexing; it is idempotent |

## Known limits

- Query embeddings are not cached yet (retrieval step).
- Near-duplicate detection across documents is not implemented yet (the embeddings now exist, so it
  can be done in the evaluation step).
- Deleting a document removes vectors and chunk text, but keeps the raw file in the blob store and the
  embeddings in the cache table; purging them is an operational task.
