# ADR-006: Redis for cache, rate limiting and job broker; Dramatiq for jobs

- Status: Accepted; the job library choice is superseded by [ADR-016](0016-taskiq-job-queue.md)
- Date: 2026-11-15

## Context

Background ingestion, caching and rate limiting are needed with minimal services.

## Decision

Redis serves cache, rate limit counters and as the broker for Dramatiq workers behind a `JobQueue` port.

## Alternatives considered

- RabbitMQ: familiar but an extra service; Dramatiq can switch brokers by configuration.
- PostgreSQL-backed queue: viable, but Redis is needed anyway.

## Consequences

Library choice is re-checked against current maintenance status in Step 3.
