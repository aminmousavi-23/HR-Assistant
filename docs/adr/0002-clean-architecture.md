# ADR-002: Clean Architecture with an enforced dependency rule

- Status: Accepted
- Date: 2026-11-15

## Context

Core logic must survive swapping the LLM, vector store, parser or framework.

## Decision

Layers: domain <- application <- (interface | infrastructure) <- bootstrap. import-linter contracts run in CI. Domain and application never import FastAPI, pydantic-settings or any client library. Only `bootstrap` wires concrete adapters.

## Alternatives considered

- Framework-centric design (LangChain or LlamaIndex as the core): lock-in. Using them inside adapters stays allowed.
- Conventions without tooling: erodes silently.

## Consequences

Slightly more boilerplate; adapters are swappable and unit tests need no infrastructure.
