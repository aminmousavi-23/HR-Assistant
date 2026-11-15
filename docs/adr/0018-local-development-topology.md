# ADR-18: Local development topology on Windows

- Status: Accepted
- Date: 2026-11-15

## Context

Development happens on Windows 11 with Docker Desktop and Ollama installed directly on the host. A final containerized deployment is planned for Step 13.

## Decision

Infrastructure (PostgreSQL 18, Qdrant 1.20, Redis 8) runs in Docker Compose with named volumes and ports bound to 127.0.0.1. The API and worker run on the host with `uv`. Ollama stays on the host. All hosts default to `127.0.0.1`, not `localhost`.

## Alternatives considered

- Everything in Compose including the app: slower edit-run cycle.
- Native Windows installs of the databases: harder to reproduce.
- Bind-mounted Windows folders for data: can corrupt Qdrant and PostgreSQL storage; named volumes avoid it.

## Consequences

When the app moves into a container, Ollama is reached at `http://host.docker.internal:11434` (verified in Step 13). Docker Desktop's WSL2 memory should be capped (see docs/03-infrastructure.md).
