# ADR-16: Taskiq on Redis Streams for background jobs

- Status: Accepted (supersedes the job library part of ADR-006)
- Date: 2026-11-15

## Context

ADR-006 planned Dramatiq and asked for a re-check in Step 3. Research on 2026-11-15: arq is maintenance-only, Dramatiq actors are sync-first, while our adapters (httpx, SQLAlchemy async, Qdrant async) are async. Taskiq is actively maintained, async-native and has a Redis Streams broker with acknowledgements.

## Decision

Use Taskiq with `taskiq-redis`: `RedisStreamBroker` plus `RedisAsyncResultBackend` with a TTL. Task handlers are plain async functions in `interface/worker/tasks.py`; `bootstrap/worker.py` registers them on the broker. Start the worker with `uv run poe worker`.

## Alternatives considered

- Dramatiq: mature, but sync-first, so async adapters need event-loop bridging.
- arq: maintenance-only.
- Celery: heavy for a one-machine project.
- PostgreSQL-backed queue (procrastinate): viable, but Redis is already required.

## Consequences

Delivery is at-least-once, so every handler must be idempotent (deterministic chunk ids already support this). A `JobQueue` port is introduced in Step 5 together with the first real job.
