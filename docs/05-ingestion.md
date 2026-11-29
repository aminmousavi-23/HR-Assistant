# 05 - Ingestion Pipeline

Code: `domain/documents/`, `application/use_cases/{register,process}_document_version.py`,
`infrastructure/{parsers,storage,postgres,queue}/`. Decisions: ADR-020, ADR-021.

## Two phases

```mermaid
flowchart LR
  subgraph Register[RegisterDocumentVersion - fast, in the API or CLI]
    A[file + metadata] --> B{validate: key, size, type}
    B --> C[SHA-256 checksum]
    C --> D{already registered?}
    D -- same file is the latest version --> E[UNCHANGED]
    D -- same file under another key --> F[DuplicateContentError]
    D -- new content --> G[store raw file, create PENDING version, enqueue job]
  end
  subgraph Process[ProcessDocumentVersion - background worker]
    H[load raw file] --> I[parse by extension]
    I --> J[structure-aware chunking]
    J --> K[normalize, hash, drop duplicate chunks]
    K --> L[replace chunks, status CHUNKED]
  end
  G --> H
```

Indexing (embeddings, vector store, activating the version and superseding the previous one) is Step 6.

## Version status

`pending` -> `processing` -> `chunked` (ready for indexing) or `failed`. Later steps add `active`,
`superseded` and `deleted`. Processing is idempotent: the queue delivers at-least-once, a
re-delivered job on a finished version does nothing, and a version left in `processing` by a crashed
worker is processed again. Parse errors are stored on the version (`error`) instead of being retried
forever.

## Rules

| Topic | Rule |
|---|---|
| Document key | lowercase slug (a-z, 0-9, hyphens), 3-120 characters; every upload under the same key is a new version |
| Accepted types | `.txt`, `.md`, `.markdown`, `.html`, `.htm`, `.docx`, `.pdf`; maximum 50 MB |
| Same bytes, same document, latest version | reported as `unchanged`, nothing is created |
| Same bytes, another document key | rejected (`DuplicateContentError`) |
| Raw files | stored once under their SHA-256 in `HR_BLOB_STORE_PATH` |
| Chunk sizes | words: target 200, maximum 300, overlap 30, minimum 30 (`HR_CHUNK_*`) |
| Chunk boundaries | never across headings; tables split by rows with the header repeated; long paragraphs split at sentence ends |
| Chunk text | `text` is the original wording; `normalized_text` goes to embeddings and the LLM |
| Duplicates | identical chunks inside one version are dropped and reported in `warnings` |

## Try it (PowerShell, services running: `uv run poe infra-up`, `uv run poe db-upgrade`)

```powershell
# process immediately, no worker needed
uv run python -m hr_assistant.bootstrap.ingest_cli samples/corpus/manifest.json --inline

# or through the queue: start a worker in one terminal ...
uv run poe worker
# ... and register in another
uv run python -m hr_assistant.bootstrap.ingest_cli samples/corpus/manifest.json

# retry versions that failed or never finished
uv run python -m hr_assistant.bootstrap.ingest_cli samples/corpus/manifest.json --inline --retry
```

Expected: eight files registered, `leave-policy` becomes versions 1 and 2, every version `chunked`.
The PDF carries a `pdf-persian` warning. Inspect the result in PostgreSQL:

```powershell
docker compose exec postgres psql -U hr -d hr_assistant -c "select d.document_key, v.version_number, v.status, v.chunk_count, v.parser_name from document_versions v join documents d on d.id = v.document_id order by 1, 2;"
```

## Manifest format

```json
{ "documents": [ {
    "file": "leave-policy-v2.md",
    "document_key": "leave-policy",
    "title": "سیاست مرخصی کارکنان",
    "doc_type": "policy",
    "department": "HR",
    "access_level": "all_employees",
    "allowed_departments": [],
    "version_label": "2.0",
    "effective_from": "2026-01-01",
    "effective_to": null
} ] }
```

`doc_type`: policy, procedure, form, faq, handbook, notice, other.
`access_level`: all_employees, managers, hr_only. Dates are ISO (`YYYY-MM-DD`). Entries are processed in
order, so list older versions first.

## Persian PDF findings (ADR-020)

Measured on a LibreOffice-generated PDF of a Persian RTL document: pypdfium2 keeps the logical order
and digits but drops ZWNJ ("می‌شود" becomes "میشود") and swaps the letters of the lam-alef ligature
("سالانه" becomes "ساالنه"); table cells and headings are flattened into paragraphs. Use DOCX, Markdown or
HTML sources for Persian documents whenever you can.

## Adding a parser

1. Implement `DocumentParser` (`name`, `extensions`, `parse`) in `infrastructure/parsers/`.
2. Add it to the `ParserRegistry` list in `bootstrap/container.py`.
3. Add tests with a real sample file.
