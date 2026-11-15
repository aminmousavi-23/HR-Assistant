# ADR-17: One Redis instance with the volatile-lru eviction policy

- Status: Accepted
- Date: 2026-11-15

## Context

Redis serves two roles: cache (should evict under memory pressure) and job broker (must never lose queued data). `maxmemory-policy` is a per-instance setting.

## Decision

Run one Redis with `--maxmemory 512mb --maxmemory-policy volatile-lru`. Rule: every cache key and every result key MUST have a TTL. Keys without TTL (queue streams) are never evicted.

## Alternatives considered

- Two Redis instances (cache and broker): cleaner isolation, but one more container on a 16 GB machine.
- allkeys-lru: could evict queued jobs.
- noeviction: the cache would fill up and start failing writes.

## Consequences

Code review and tests must enforce the TTL rule for every cache adapter (Step 10).
