# ADR-007: Ollama native HTTP API behind LLMClient and Embedder ports

- Status: Accepted
- Date: 2026-11-15

## Context

Small local models need per-request control of context size and reasoning output.

## Decision

Thin httpx adapters call the native Ollama API (`/api/chat`, `/api/embed`) so `num_ctx`, `think` and JSON-schema output can be set per request. A second adapter for an OpenAI-compatible API can be added later.

## Alternatives considered

- OpenAI-compatible endpoint only: loses per-request `num_ctx` and `think` control.
- Framework integrations: lock-in.

## Consequences

We own a small amount of adapter code and gain full control.
