# ADR-25: Evidence-based relevance judging for retrieval evaluation

- Status: Accepted (retrieval only; generation metrics follow in Step 11)
- Date: 2026-11-17

## Context

Every later decision (hybrid weights, reranker, query rewriting, embedding model, chunk size) needs numbers. Chunk ids change whenever the chunker, the chunk size or the model changes, so a dataset that points at chunk ids would break on every experiment. An LLM judge on a 4B model would add noise to the measurement itself.

## Decision

Each golden case lists evidence: a document key, optionally a version, and a phrase. A retrieved chunk is relevant when it belongs to that document (and version) and its normalized text contains the normalized phrase. Metrics are computed on ranked lists: hit@k, recall@k (share of evidence items found), MRR and binary nDCG; plus safety counters (access violations = forbidden documents received + hits the second access check had to drop; stale versions) and latency. Questions are asked as the case's own role and department. The dataset is validated against the stored chunks (`eval_cli validate`) and, without any service, against the sample corpus in a unit test, so a failing case means a retrieval problem and not a typo. Reports are JSON files that can be compared case by case.

## Alternatives considered

- Chunk ids in the dataset: break on every re-chunk.
- LLM-as-judge for relevance: slow, noisy with small models, and not reproducible.
- Hand-labelled spans per chunk: precise but expensive to maintain while the corpus is still changing.

## Consequences

A phrase must be chosen so that it appears in one chunk; evidence split across a chunk boundary is reported by `validate`. The dataset is small (44 cases over 8 documents) and measures plumbing and obvious weaknesses, not statistical significance; it grows with the corpus. Abstention (answering 'I don't know') is a generation behavior and is evaluated in Step 11; here we only record the top scores of unanswerable questions to help calibrate a threshold.
