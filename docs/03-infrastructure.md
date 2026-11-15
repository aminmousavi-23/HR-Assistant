# 03 - Local Infrastructure

## Topology (development)

| Component | Runs where | Address | Data |
|---|---|---|---|
| PostgreSQL 18 | Docker | 127.0.0.1:5432 | named volume `postgres_data` |
| Qdrant 1.20.0 | Docker | 127.0.0.1:6333 (REST), 6334 (gRPC) | named volume `qdrant_data` |
| Redis 8 | Docker | 127.0.0.1:6379 | named volume `redis_data` |
| Ollama | Windows host | 127.0.0.1:11434 | Ollama's own model store |
| API and worker | Windows host (uv) | 127.0.0.1:8000 | none |

See ADR-017 (Redis eviction) and ADR-018 (topology).

## Everyday commands (PowerShell)

```powershell
uv run poe infra-up        # start PostgreSQL, Qdrant, Redis and wait until healthy
uv run poe infra-ps        # status and health
uv run poe infra-logs      # follow logs
uv run poe infra-down      # stop (data is kept)
uv run poe db-upgrade      # apply migrations
uv run poe db-check        # fail if models and migrations differ
uv run poe worker          # start the background worker
uv run poe smoke-queue     # send a ping job and wait for the worker's answer
```

Reset everything (DELETES all data): `docker compose down -v`.

## Changing the database schema

1. Edit `src/hr_assistant/infrastructure/postgres/models.py`.
2. `uv run alembic revision --autogenerate -m "short description"`
3. Read the generated file in `migrations/versions/`; fix anything odd.
4. `uv run poe db-upgrade`, then `uv run poe db-check`.
5. Commit models and migration together.

## Windows notes

- Cap Docker Desktop's memory so it leaves room for Ollama models. Create `%UserProfile%\.wslconfig`:

  ```ini
  [wsl2]
  memory=4GB
  processors=6
  swap=2GB
  ```

  Then run `wsl --shutdown` and restart Docker Desktop.
- Use `127.0.0.1`, not `localhost`, in URLs (IPv6 fallback can add delay).
- Never bind-mount Windows folders for database data; use the named volumes.
- If Persian text looks garbled in the console: `$env:PYTHONUTF8 = "1"`.
