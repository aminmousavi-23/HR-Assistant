<div align="center">

# HR Assistant (RAG)

**Ask about company policy in Persian or English. Get a grounded answer with citations.**

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![Ollama](https://img.shields.io/badge/Ollama-local-7c3aed?logo=ollama&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)
![Qdrant](https://img.shields.io/badge/Qdrant-DC244C?logo=qdrant&logoColor=white)
![Redis](https://img.shields.io/badge/Redis-FF4438?logo=redis&logoColor=white)
![Docker](https://img.shields.io/badge/Docker_Compose-2496ED?logo=docker&logoColor=white)

</div>

A production-grade internal HR assistant. Employees ask questions about company policies in Persian or
English and get grounded answers with citations (document, section, page). It runs fully locally on
Ollama and is built with Clean Architecture so that every external dependency (LLM, embedder, vector
store, reranker, cache, parser) can be swapped by configuration.

## Status

Step 7 (retrieval evaluation). PostgreSQL, Qdrant and Redis run in Docker Compose, migrations are in place,
the health API probes every dependency including Ollama, and a Taskiq worker skeleton exists.
Ingestion, retrieval and generation arrive in later steps.

## Quick start (Windows / PowerShell)

```powershell
# 1) Install uv (once), then restart the terminal
winget install --id=astral-sh.uv -e

# 2) Create the environment and install everything (also creates uv.lock)
uv python install 3.12
uv sync

# 3) Local configuration (edit the password in .env)
Copy-Item .env.example .env

# 4) Start PostgreSQL, Qdrant and Redis, then create the database schema
uv run poe infra-up
uv run poe db-upgrade

# 5) Make sure Ollama has the models (Ollama runs directly on Windows)
ollama pull embeddinggemma
ollama pull gemma3:4b

# 6) Run every quality gate: lint, format, types, architecture rules, tests
uv run poe check

# 7) Start the API
uv run poe serve
# then open http://127.0.0.1:8000/docs  or  http://127.0.0.1:8000/health/ready
```

If Persian text appears garbled in the console, run `$env:PYTHONUTF8 = "1"` first.

## Commands

| Command | Purpose |
|---|---|
| `uv run poe check` | all quality gates (same as CI) |
| `uv run poe lint` / `format` | ruff lint / auto-format |
| `uv run poe typecheck` | mypy (strict) |
| `uv run poe arch` | Clean Architecture dependency rules (import-linter) |
| `uv run poe test` / `cov` | tests / tests with coverage |
| `uv run poe serve` | API with auto-reload |

## Documentation

- [Requirements](docs/00-requirements.md)
- [Architecture](docs/01-architecture.md)
- [Repository guide](docs/02-repository-guide.md)
- [Local infrastructure](docs/03-infrastructure.md)
- [Persian text pipeline](docs/04-persian-text-pipeline.md)
- [Ingestion pipeline](docs/05-ingestion.md)
- [Indexing and search](docs/06-indexing.md)
- [Retrieval evaluation](docs/07-evaluation.md)
- [Architecture Decision Records](docs/adr/README.md)
