# HR Assistant (RAG)

[English](#english) | [فارسی](#فارسی)

---

## English

A production-grade internal HR assistant. Employees ask questions about company policies in Persian or
English and get grounded answers with citations (document, section, page). It runs fully locally on
Ollama and is built with Clean Architecture so that every external dependency (LLM, embedder, vector
store, reranker, cache, parser) can be swapped by configuration.

Status: Step 2 (repository skeleton). A walking skeleton exists: configuration, structured logging,
a health API, tests, architecture rules, and a Dockerfile. Retrieval and generation arrive in later steps.

### Quick start (Windows / PowerShell)

```powershell
# 1) Install uv (once), then restart the terminal
winget install --id=astral-sh.uv -e

# 2) Create the environment and install everything (also creates uv.lock)
uv python install 3.12
uv sync

# 3) Local configuration
Copy-Item .env.example .env

# 4) Run every quality gate: lint, format, types, architecture rules, tests
uv run poe check

# 5) Start the API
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
- [Architecture Decision Records](docs/adr/README.md)

---

<div dir="rtl">

## فارسی

یک دستیار منابع انسانی داخلی در سطح production. کارمندان سؤال‌های خود را درباره‌ی سیاست‌های شرکت به فارسی
یا انگلیسی می‌پرسند و پاسخ مستند همراه با ارجاع (سند، بخش، صفحه) می‌گیرند. کل سیستم به‌صورت محلی روی Ollama
اجرا می‌شود و با Clean Architecture ساخته شده است تا هر وابستگی خارجی (LLM، embedder، vector store، reranker،
cache، parser) فقط با تغییر پیکربندی قابل تعویض باشد.

وضعیت: گام ۲ (اسکلت repository). یک «walking skeleton» وجود دارد: پیکربندی، لاگ ساختاریافته، API سلامت،
تست‌ها، قواعد معماری و Dockerfile. retrieval و generation در گام‌های بعد اضافه می‌شوند.

### شروع سریع (Windows / PowerShell)

```powershell
# ۱) نصب uv (یک بار) و سپس باز کردن مجدد ترمینال
winget install --id=astral-sh.uv -e

# ۲) ساخت محیط و نصب وابستگی‌ها (uv.lock هم ساخته می‌شود)
uv python install 3.12
uv sync

# ۳) پیکربندی محلی
Copy-Item .env.example .env

# ۴) اجرای همه‌ی quality gateها: lint، format، type، قواعد معماری، تست
uv run poe check

# ۵) اجرای API
uv run poe serve
# سپس http://127.0.0.1:8000/docs یا http://127.0.0.1:8000/health/ready را باز کنید
```

اگر متن فارسی در کنسول خراب نمایش داده شد، ابتدا `$env:PYTHONUTF8 = "1"` را اجرا کنید.

### مستندات

- [نیازمندی‌ها](docs/00-requirements.md)
- [معماری](docs/01-architecture.md)
- [راهنمای repository](docs/02-repository-guide.md)
- [ADRها](docs/adr/README.md)

</div>
