# 07 - Retrieval Evaluation

Code: `domain/evaluation/`, `application/use_cases/{run_retrieval_eval,validate_golden_dataset}.py`,
`bootstrap/eval_cli.py`. Data: `eval/golden/v0.jsonl`, `eval/thresholds.json`. Decision: ADR-025.

## Why now

Before building query rewriting, reranking or parent-child retrieval, we measure the plain hybrid
search from Step 6. Every later change must beat this baseline with numbers.

## The golden dataset (v0)

44 cases over the 8 sample documents, asked by different roles:

| Category      | Cases | What it checks                                                    |
|---------------|-------|-------------------------------------------------------------------|
| factual       | 11    | direct questions with one clear answer                            |
| version       | 3     | the current rule (2026) wins; the superseded numbers never appear |
| table         | 4     | answers that live in table rows (one is in the Persian PDF)       |
| number        | 3     | Persian digits, thousands separators                              |
| spelling      | 4     | Arabic yeh/kaf, a joined verb, a split compound word              |
| cross_lingual | 5     | English question over Persian documents and the reverse           |
| english       | 3     | English document                                                  |
| restricted    | 4     | access control for employee, manager, HR specialist, auditor      |
| unanswerable  | 5     | nothing in the corpus answers it                                  |
| multi         | 2     | two pieces of evidence are needed                                 |

A case is one JSON line:

```json
{
  "id": "f01",
  "category": "factual",
  "query": "مرخصی استحقاقی سالانه چند روز است؟",
  "role": "employee",
  "department": "Sales",
  "expected": [
    {
      "document_key": "leave-policy",
      "version": 2,
      "text": "26 روز مرخصی استحقاقی"
    }
  ]
}
```

`forbidden_documents` lists documents this caller must never receive. A case without `expected` is
unanswerable (or a pure access-denied case). `version` is optional.

**Relevance** means: the retrieved chunk is from the expected document (and version) and its
normalized text contains the normalized evidence phrase. Digits, Arabic letters and ZWNJ therefore do
not matter when writing evidence, and re-chunking never invalidates the dataset.

## Metrics

| Metric          | Meaning                                                                                               |
|-----------------|-------------------------------------------------------------------------------------------------------|
| hit@k           | share of answerable cases with at least one piece of evidence in the top k                            |
| recall@k        | share of all evidence items found in the top k                                                        |
| MRR             | mean of 1 / rank of the first relevant chunk                                                          |
| nDCG@5          | ranking quality; each evidence item counts once                                                       |
| acl_violations  | forbidden documents received, plus hits the second access check had to drop (must be 0)               |
| stale_hits      | hits from another version than the expected one (must be 0)                                           |
| top_score_*     | mean best score for answerable versus unanswerable cases (use `--mode dense` for a calibrated cosine) |
| latency p50/p95 | end to end per query, including the query embedding                                                   |

Targets from the requirements: Recall@5 >= 0.85, MRR >= 0.6, access violations = 0 (`eval/thresholds.json`). They are
hypotheses; re-baseline after the first real run.

## Commands (PowerShell; corpus ingested and indexed, see docs/06-indexing.md)

```powershell
# 1) dataset sanity: every evidence phrase exists in the stored chunks
uv run python -m hr_assistant.bootstrap.eval_cli validate

# 2) the baseline: hybrid, plus dense-only and sparse-only for comparison
uv run python -m hr_assistant.bootstrap.eval_cli run --label baseline --mode all

# 3) after any change (new chunker, model, reranker ...)
uv run python -m hr_assistant.bootstrap.eval_cli run --label after-change
uv run python -m hr_assistant.bootstrap.eval_cli compare data/eval/reports/<old>.json data/eval/reports/<new>.json

# CI-style gate: exit code 1 when a threshold fails
uv run python -m hr_assistant.bootstrap.eval_cli run --label ci --gate
```

Reports go to `data/eval/reports/` (not in git). Copy the baseline you want to keep to
`eval/baselines/` and commit it.

## Comparing embedding models

```powershell
uv run python -m hr_assistant.bootstrap.eval_cli run --label gemma --mode all
# edit .env: HR_OLLAMA_EMBEDDING_MODEL=bge-m3, HR_OLLAMA_EMBEDDING_DIMENSIONS=1024
uv run python -m hr_assistant.bootstrap.corpus_cli reindex
uv run python -m hr_assistant.bootstrap.eval_cli run --label bge-m3 --mode all
uv run python -m hr_assistant.bootstrap.eval_cli compare <gemma hybrid>.json <bge-m3 hybrid>.json
```

## Reading a result

- Low `sparse` and high `dense` on spelling cases: the tokenizer misses a variant.
- Low scores only on the PDF cases: the extraction problems from ADR-020.
- `stale_hits` or `acl_violations` above 0: a bug in activation or in the filter. Stop and fix it.
- A case that fails in every mode usually means the chunk boundary separates question and answer;
  look at the printed `got:` lines.

## Limits of v0

44 cases are enough to catch broken behavior, not to rank two good configurations by one point.
The dataset grows with the corpus (target 80 or more). Generation quality, citations and abstention are
evaluated in Step 11.
