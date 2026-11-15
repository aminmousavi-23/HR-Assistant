# ADR-005: PostgreSQL as system of record

- Status: Accepted
- Date: 2026-11-15

## Context

Documents, versions, users, jobs, audit and interaction logs need transactions and relations.

## Decision

PostgreSQL holds all relational data. Qdrant is a derived index that can be rebuilt from PostgreSQL and the blob store.

## Alternatives considered

- SQLite: concurrent API and worker writers.
- MongoDB: weaker relations and transactions for this data.

## Consequences

Re-indexing is always possible from the source of truth.
