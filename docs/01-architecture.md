# 01 - Architecture

Status: accepted (Step 1). See `docs/adr/` for the decision records.

## 1. Containers (C4 level 2)

```mermaid
flowchart LR
  user([Employee / Manager / HR]) -->|HTTPS| ui[Web UI<br/>React SPA]
  ui -->|REST + SSE| api[API service<br/>FastAPI]
  api --> pg[(PostgreSQL<br/>metadata, users, audit, interaction log)]
  api --> qd[(Qdrant<br/>dense + sparse vectors, ACL payload)]
  api --> rd[(Redis<br/>cache, rate limit, job broker)]
  api --> blob[(Blob store<br/>raw files volume)]
  api -->|chat / embed| ollama[Ollama<br/>gemma3, qwen3, embeddinggemma]
  worker[Ingestion worker<br/>same codebase] -->|consume jobs| rd
  worker --> pg
  worker --> qd
  worker --> blob
  worker -->|embed| ollama
```

## 2. Layers and the dependency rule

```mermaid
flowchart TB
  subgraph IF[Interface layer]
    http[FastAPI routers and schemas]
    wrk[Worker entrypoints and CLI]
  end
  subgraph APP[Application layer]
    uc[Use cases: AskQuestion, IngestDocument, DeleteDocument, ReindexCorpus, SubmitFeedback]
    ports{{Ports: LLMClient, Embedder, SparseEncoder, ChunkIndex, Reranker, DocumentParser, Cache, JobQueue, BlobStore, Repositories, AuditLog, InteractionLog, IdentityProvider, Clock}}
  end
  subgraph DOM[Domain layer]
    ent[Entities: Document, DocumentVersion, Chunk, Principal, AccessPolicy, Citation]
    svc[Services: TextNormalizer, ChunkingRules, CitationResolver]
  end
  subgraph INF[Infrastructure layer]
    ad[Adapters: Ollama, Qdrant, SQLAlchemy, Redis, Dramatiq, PyMuPDF, python-docx]
  end
  IF --> APP --> DOM
  INF -. implements .-> ports
  BOOT[bootstrap: composition root] --> IF
  BOOT --> INF
```

Dependencies point inward only: `bootstrap` -> (`interface` | `infrastructure`) -> `application` -> `domain`.
`interface` and `infrastructure` must not import each other. This is enforced in CI with import-linter
(`uv run poe arch`).

## 3. Ingestion flow

```mermaid
flowchart LR
  A[Upload + metadata] --> B[Store raw file + checksum]
  B --> C{Same checksum exists?}
  C -- yes --> Z[Reject or link to existing]
  C -- no --> D[Enqueue job]
  D --> E[Parse by format]
  E --> F[Normalize fa/en text]
  F --> G[Structure-aware chunking]
  G --> H[Chunk dedup by content hash]
  H --> I[Dense embed + sparse encode]
  I --> J[Upsert to versioned index with ACL payload]
  J --> K[Activate new version, retire previous]
  K --> L[Audit event + cache epoch bump]
```

## 4. Query flow

```mermaid
sequenceDiagram
  participant U as UI
  participant API
  participant AQ as AskQuestion
  participant IDX as ChunkIndex (Qdrant)
  participant RR as Reranker
  participant LLM as LLMClient (Ollama)
  participant PG as PostgreSQL
  U->>API: question + JWT
  API->>AQ: question, Principal
  AQ->>AQ: normalize, detect language, ACL-scoped cache lookup
  AQ->>IDX: hybrid search (dense + sparse, ACL filter, effective-date filter)
  IDX-->>AQ: top-N candidates
  AQ->>RR: rerank
  RR-->>AQ: top-k
  AQ->>AQ: authz assertion, injection screening, budgeted context build
  AQ->>LLM: grounded prompt (JSON schema, explicit num_ctx)
  LLM-->>AQ: structured answer
  AQ->>AQ: validate, verify citations, no-answer rule
  AQ->>PG: interaction log + audit
  AQ-->>API: stream answer + citations
  API-->>U: SSE
```

## 5. Logical data model

PostgreSQL: `users`, `roles`, `departments`, `documents`, `document_versions`, `ingestion_jobs`,
`chunks` (metadata mirror), `interactions`, `feedback`, `audit_events`.

Qdrant payload per chunk: `chunk_id`, `document_id`, `version_id`, `section_path`, `page_start`,
`page_end`, `language`, `access_level`, `allowed_roles`, `allowed_departments`, `effective_from`,
`effective_to`, `status`, `normalizer_version`, `chunker_version`.

`chunk_id` is a deterministic hash of (document, version, normalized chunk text, chunker version) so an
incremental update re-embeds only changed chunks.

Deletion is two-phase: tombstone in PostgreSQL, delete from Qdrant, then bump `content_epoch`, which is
part of every cache key.

## 6. Extension seams (designed now, implemented later)

| Future capability | Seam in place |
|---|---|
| Function Calling | `ToolRegistry` port and `Tool` protocol in the application layer (empty adapter). Retrieval is a standalone `RetrievalService` that can become a `search_policies` tool. |
| Agentic workflows | `Orchestrator` port; `RagOrchestrator` is the default, `AgentOrchestrator` can replace it. |
| Fine-tuning | `interactions` table: raw and normalized query, retrieved chunks with scores and `index_version`, prompt version, model, answer, citations, feedback. A CLI exports anonymized JSONL. |

## 7. Architectural risks

1. Streaming vs structured output: streaming a complete JSON document is awkward. Step 9 decides between
   incremental parsing of the `answer` field and streamed text with citation markers resolved afterwards.
2. Cross-lingual retrieval: BM25 is monolingual, so Persian questions over English documents rely on the
   dense side. Step 8 evaluates bilingual query expansion.
3. Persian PDF text extraction (reversed order, presentation forms) is handled by normalization and tests
   on the synthetic corpus.
