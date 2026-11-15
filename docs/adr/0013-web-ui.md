# ADR-013: React single-page UI

- Status: Accepted (details in the API/UI step)
- Date: 2026-11-15

## Context

A simple but good UI with RTL support, streaming and a citations panel.

## Decision

React + Vite + TypeScript + Tailwind with shadcn/ui, talking to the REST API and SSE. Static build served by the reverse proxy.

## Alternatives considered

- HTMX: simpler, but weaker for streaming markdown and citation panels.
- Streamlit/Gradio: limited RTL and UX control.

## Consequences

A small frontend toolchain is added to the repository.
