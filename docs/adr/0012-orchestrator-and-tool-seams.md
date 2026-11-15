# ADR-012: Orchestrator and ToolRegistry seams

- Status: Accepted
- Date: 2026-11-15

## Context

Function Calling and agents are planned but out of scope now.

## Decision

`AskQuestion` depends on an `Orchestrator` port. `RagOrchestrator` (single pass) is the default. A `ToolRegistry` port exists with no adapter. Retrieval is a standalone service.

## Alternatives considered

- Pipeline hard-coded in one function: adding agents later means a rewrite.

## Consequences

Small abstraction cost now, no rewrite later.
