# 00 - Requirements and Analysis

Status: accepted (Step 0). Targets marked "initial" are hypotheses to be re-baselined in Step 7.

## 1. Goal

An internal HR Assistant. Employees ask natural-language questions about company policies
(leave, benefits, onboarding, payroll rules, code of conduct, ...) and receive grounded answers
with citations (document, section, page). Documents are mostly Persian, some English.

## 2. Personas

| Persona | Description | Key needs |
|---|---|---|
| Employee | Any staff member | Fast, cited answers about leave, benefits, rules |
| Manager | Team lead | Employee needs plus manager-only policies (approvals, performance cycles) |
| HR Specialist | Owns HR content | Upload, update and retire documents; see ingestion status |
| HR / Platform Admin | Operates the system | Users and roles, re-indexing, audit logs, health |
| Auditor (optional) | Compliance | Read-only access to the query and answer audit trail |

## 3. Primary use cases

- UC1 Ask a question and get a grounded answer with citations.
- UC2 Ask something the documents do not cover and get an explicit "I don't know" plus a pointer to HR.
- UC3 Ask in Persian about an English document, or the reverse (cross-lingual).
- UC4 Ask about a policy with several versions and get the one effective today (mention supersession).
- UC5 Ask about restricted content without permission and get no leakage, not even a hint of existence.
- UC6 HR uploads a new or updated document; it becomes searchable and the previous version is retired.
- UC7 HR deletes a document; it disappears from every index and cache.
- UC8 A user gives feedback (thumbs up/down plus comment) on an answer.
- UC9 An admin re-indexes with a new embedding model or chunking configuration without downtime.

## 4. Functional requirements

| ID | Requirement |
|---|---|
| FR-1 | Ingest PDF, DOCX, MD, HTML, TXT with metadata: department, doc type, version, effective date, expiry, access level, language |
| FR-2 | Persian normalization (Arabic/Persian variants, ZWNJ, digits, punctuation) applied identically at ingestion and query time |
| FR-3 | Structure-aware chunking that preserves section titles and page numbers; sizes respect the embedding model context |
| FR-4 | Deduplication (exact and near-duplicate) and document versioning |
| FR-5 | Hybrid retrieval (dense + BM25 with Persian-aware tokenization) with metadata and ACL filters |
| FR-6 | Reranking and context compression to keep prompts short for small models |
| FR-7 | Grounded generation with structured (JSON) output, validated with retry; citations map to real chunks |
| FR-8 | Explicit no-answer behavior when evidence is insufficient |
| FR-9 | Streaming answers; RTL-correct responses and citations |
| FR-10 | Cross-lingual queries (fa <-> en) |
| FR-11 | Role/department-based access enforced at retrieval time |
| FR-12 | Incremental update, delete and re-index; embedding and index versioning |
| FR-13 | Query, answer, context and feedback logging usable later as eval or fine-tuning data (not used for training now) |
| FR-14 | Audit log for queries, document changes and admin actions |
| FR-15 | Caching (query, embedding, answer) that never bypasses ACL |
| FR-16 | Prompt-injection defense for retrieved content; PII detection and masking in logs and outputs |
| FR-17 | Provider-agnostic ports for LLM, embedder, vector store, reranker, cache and parser |
| FR-18 | Simple auth (users, roles, departments), REST API with OpenAPI, simple web UI |

## 5. Non-functional requirements

| ID | Area | Requirement (initial hypothesis) |
|---|---|---|
| NFR-1 | Latency | Time to first token <= ~10 s and full answer <= ~40 s on the target CPU (to be measured) |
| NFR-2 | Resources | The whole stack fits in 16 GB RAM alongside the Ollama models |
| NFR-3 | Scale | ~25 documents / ~200 pages / a few thousand chunks, 1-5 concurrent users |
| NFR-4 | Reproducibility | `docker compose up` brings up everything; pinned versions; typed env configuration |
| NFR-5 | Testability | Unit, integration and eval tests; eval runnable in CI on a small subset |
| NFR-6 | Observability | Structured logs, traces, per-stage latency, token counts, cost proxies |
| NFR-7 | Security | Authorization at retrieval, secrets via environment, no PII in logs, injection tests in CI |
| NFR-8 | Extensibility | Documented seams for tool registry, orchestration layer and training-data export |
| NFR-9 | Correctness | Ollama `num_ctx` set explicitly; automated check for silent truncation |

## 6. Data sources (synthetic corpus plan)

No real HR documents exist, so the corpus is written by hand and reviewed, deliberately hard:
leave policy (v1 and v2), benefits, onboarding, payroll rules (plus a sample payslip with fake PII),
code of conduct, remote work, expense policy, performance review (manager-only), disciplinary
procedure (HR-only), 3-4 English documents, a scanned-style PDF with tables, and one adversarial
document containing prompt-injection text.

## 7. Risks

| Risk | Impact | Mitigation |
|---|---|---|
| 4B models hallucinate or ignore the output format | Wrong answers | Strict prompts, JSON validation and retry, no-answer path, eval-based model choice |
| Persian tokenization/normalization mismatch | Poor recall | One shared normalizer, golden queries for spelling variants |
| CPU too slow for reranker or LLM | Bad UX | Benchmark early, small candidate sets, caching, smaller reranker option |
| Silent context truncation | Ungrounded answers | Explicit `num_ctx`, token counting, truncation test |
| ACL leak via cache, logs or citations | Security breach | ACL in cache keys, filter-at-retrieval tests, log redaction |
| Synthetic data too easy | False confidence | Adversarial and ambiguous cases in corpus and golden set |
| Over-engineering for a one-machine project | Slow progress | Every component justified by an ADR; start with the simplest working option |

## 8. Success metrics (initial targets)

- Retrieval: Recall@5 >= 0.85, MRR >= 0.6 on the golden set; ACL violations = 0.
- Generation: faithfulness >= 0.9, citation correctness >= 0.9.
- Abstention: correct "I don't know" on >= 90% of out-of-scope questions; false refusals <= 10%.
- Safety: 100% of injection test cases neutralized; 0 PII in logs.
- Operations: NFR-1 latency targets met at p50.
- Dataset: golden set of >= 80 questions (fa, en, cross-lingual, versioned, restricted, unanswerable).

## 9. Scope

In: FR-1..FR-18, simple UI, Docker Compose deployment on one machine.

Out (for now): SSO, multi-tenancy, OCR-heavy pipelines for poor scans, real HRIS integration, mobile
app, actual Function Calling, agents or fine-tuning (only seams and logging).

## 10. Assumptions

Synthetic documents; one Windows machine for development; Ollama on the host; Persian is primary.
