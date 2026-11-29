# HR Assistant (RAG)

[English](#english) | [فارسی](#فارسی)

---

## English

A production-grade internal HR assistant. Employees ask questions about company policies in Persian or
English and get grounded answers with citations (document, section, page). It runs fully locally on
Ollama and is built with Clean Architecture so that every external dependency (LLM, embedder, vector
store, reranker, cache, parser) can be swapped by configuration.

Status: Step 7 (retrieval evaluation). PostgreSQL, Qdrant and Redis run in Docker Compose, migrations are in place,
the health API probes every dependency including Ollama, and a Taskiq worker skeleton exists.
Ingestion, retrieval and generation arrive in later steps.

### Quick start (Windows / PowerShell)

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

### Commands

| Command | Purpose |
|---|---|
| `uv run poe check` | all quality gates (same as CI) |
| `uv run poe lint` / `format` | ruff lint / auto-format |
| `uv run poe typecheck` | mypy (strict) |
| `uv run poe arch` | Clean Architecture dependency rules (import-linter) |
| `uv run poe test` / `cov` | tests / tests with coverage |
| `uv run poe serve` | API with auto-reload |

### Documentation

- [Requirements](docs/00-requirements.md)
- [Architecture](docs/01-architecture.md)
- [Repository guide](docs/02-repository-guide.md)
- [Local infrastructure](docs/03-infrastructure.md)
- [Persian text pipeline](docs/04-persian-text-pipeline.md)
- [Ingestion pipeline](docs/05-ingestion.md)
- [Indexing and search](docs/06-indexing.md)
- [Retrieval evaluation](docs/07-evaluation.md)
- [Architecture Decision Records](docs/adr/README.md)

---

<div dir="rtl">

## فارسی

یک دستیار منابع انسانی داخلی در سطح production. کارمندان سؤال‌های خود را درباره‌ی سیاست‌های شرکت به فارسی
یا انگلیسی می‌پرسند و پاسخ مستند همراه با ارجاع (سند، بخش، صفحه) می‌گیرند. کل سیستم به‌صورت محلی روی Ollama
اجرا می‌شود و با Clean Architecture ساخته شده است تا هر وابستگی خارجی (LLM، embedder، vector store، reranker،
cache، parser) فقط با تغییر پیکربندی قابل تعویض باشد.

وضعیت: گام ۷ (ارزیابی retrieval). PostgreSQL و Qdrant و Redis با Docker Compose اجرا می‌شوند، migrationها آماده‌اند،
API سلامت همه‌ی وابستگی‌ها از جمله Ollama را چک می‌کند و اسکلت worker با Taskiq وجود دارد.
ingestion و retrieval و generation در گام‌های بعد اضافه می‌شوند.

### شروع سریع (Windows / PowerShell)

```powershell
# ۱) نصب uv (یک بار) و سپس باز کردن مجدد ترمینال
winget install --id=astral-sh.uv -e

# ۲) ساخت محیط و نصب وابستگی‌ها (uv.lock هم ساخته می‌شود)
uv python install 3.12
uv sync

# ۳) پیکربندی محلی (رمز را در .env تغییر دهید)
Copy-Item .env.example .env

# ۴) اجرای PostgreSQL، Qdrant و Redis و ساخت schema دیتابیس
uv run poe infra-up
uv run poe db-upgrade

# ۵) اطمینان از وجود مدل‌ها در Ollama (Ollama مستقیم روی Windows اجرا می‌شود)
ollama pull embeddinggemma
ollama pull gemma3:4b

# ۶) اجرای همه‌ی quality gateها: lint، format، type، قواعد معماری، تست
uv run poe check

# ۷) اجرای API
uv run poe serve
# سپس http://127.0.0.1:8000/docs یا http://127.0.0.1:8000/health/ready را باز کنید
```

اگر متن فارسی در کنسول خراب نمایش داده شد، ابتدا `$env:PYTHONUTF8 = "1"` را اجرا کنید.

### مستندات

- [نیازمندی‌ها](docs/00-requirements.md)
- [معماری](docs/01-architecture.md)
- [راهنمای repository](docs/02-repository-guide.md)
- [زیرساخت محلی](docs/03-infrastructure.md)
- [پردازش متن فارسی](docs/04-persian-text-pipeline.md)
- [pipeline ingestion](docs/05-ingestion.md)
- [indexing و جستجو](docs/06-indexing.md)
- [ارزیابی retrieval](docs/07-evaluation.md)
- [ADRها](docs/adr/README.md)

</div>
