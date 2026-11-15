# ADR-014: OpenTelemetry and structured logging

- Status: Accepted (backend chosen in Step 12)
- Date: 2026-11-15

## Context

CPU-only inference makes latency the main risk, so every stage must be measured.

## Decision

Structured JSON logs with structlog from day one, OpenTelemetry for traces and metrics. The trace backend is chosen later with memory limits in mind.

## Alternatives considered

- Full LLM observability platforms: too heavy for 16 GB.

## Consequences

Per-stage latency and token counts are first-class data.
