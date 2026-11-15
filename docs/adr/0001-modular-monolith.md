# ADR-001: Modular monolith with API and worker processes

- Status: Accepted
- Date: 2026-11-15

## Context

One developer, one machine with 16 GB RAM, and a need for background ingestion next to a low-latency API.

## Decision

One codebase and one Python package, built into one image and run as two process types: `api` and `worker`. Module boundaries are enforced by ports and import-linter, not by the network.

## Alternatives considered

- Microservices: operational cost exceeds the benefit on one machine. The ports keep a later split cheap.
- Single process without a worker: ingestion would block the API and could not be retried.

## Consequences

Simple deployment and shared domain code. API and worker must stay stateless.
