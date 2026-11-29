# Architecture Decision Records

ADRs are immutable: to change a decision, write a new ADR that supersedes the old one.

| ADR | Title | Status |
|---|---|---|
| [001](0001-modular-monolith.md) | Modular monolith with API and worker processes | Accepted |
| [002](0002-clean-architecture.md) | Clean Architecture with an enforced dependency rule | Accepted |
| [003](0003-python-stack.md) | Python 3.12+ with FastAPI, Pydantic v2, SQLAlchemy 2 (async), Alembic, uv | Accepted |
| [004](0004-qdrant-hybrid-store.md) | Qdrant for dense and sparse vectors with payload filters | Accepted |
| [005](0005-postgresql-system-of-record.md) | PostgreSQL as system of record | Accepted |
| [006](0006-redis-and-job-queue.md) | Redis for cache, rate limiting and job broker; Dramatiq for jobs | Accepted; the job library choice is superseded by [ADR-016](0016-taskiq-job-queue.md) |
| [007](0007-ollama-native-adapters.md) | Ollama native HTTP API behind LLMClient and Embedder ports | Accepted |
| [008](0008-embedding-and-index-versioning.md) | Embedding choice and versioned indexes | Accepted |
| [009](0009-sparse-retrieval-persian.md) | Persian-aware sparse retrieval | Accepted (spike in Step 6); the tokenization library choice is superseded by [ADR-019](0019-pure-python-persian-text-pipeline.md) |
| [010](0010-chunk-level-access-control.md) | Chunk-level access control enforced at retrieval | Accepted |
| [011](0011-document-parsing.md) | Parsers behind a DocumentParser port | Superseded by [ADR-020](0020-document-parsing-libraries.md) |
| [012](0012-orchestrator-and-tool-seams.md) | Orchestrator and ToolRegistry seams | Accepted |
| [013](0013-web-ui.md) | React single-page UI | Accepted (details in the API/UI step) |
| [014](0014-observability.md) | OpenTelemetry and structured logging | Accepted (backend chosen in Step 12) |
| [015](0015-evaluation-harness.md) | Framework-independent evaluation harness | Accepted (details in Steps 7 and 11) |
| [016](0016-taskiq-job-queue.md) | Taskiq on Redis Streams for background jobs | Accepted (supersedes the job library part of ADR-006) |
| [017](0017-single-redis-volatile-lru.md) | One Redis instance with the volatile-lru eviction policy | Accepted |
| [018](0018-local-development-topology.md) | Local development topology on Windows | Accepted |
| [019](0019-pure-python-persian-text-pipeline.md) | Pure-Python Persian text pipeline in the domain layer | Accepted (supersedes the tokenization part of ADR-009) |
| [020](0020-document-parsing-libraries.md) | Document parsing libraries, based on measured Persian PDF extraction | Accepted (supersedes ADR-011) |
| [021](0021-chunk-identity-and-deduplication.md) | Chunk identity, content hashes and deduplication | Accepted (refines ADR-008) |
| [022](0022-index-profile-and-live-alias.md) | Index profile, versioned collections and a live alias | Accepted (refines ADR-008) |
| [023](0023-version-activation-and-validity-windows.md) | Version activation with validity windows | Accepted |
| [024](0024-sparse-vectors-and-hybrid-fusion.md) | Sparse keyword vectors and reciprocal rank fusion in Qdrant | Accepted (supersedes the open question in ADR-009; Qdrant native BM25 still to be compared in Step 8) |
| [025](0025-evidence-based-retrieval-evaluation.md) | Evidence-based relevance judging for retrieval evaluation | Accepted (retrieval only; generation metrics follow in Step 11) |
