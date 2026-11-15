# ADR-015: Framework-independent evaluation harness

- Status: Accepted (details in Steps 7 and 11)
- Date: 2026-11-15

## Context

We must compare models and configurations on our own Persian golden dataset.

## Decision

A small in-repo harness runs retrieval metrics and generation checks, with deterministic metrics first. A local 4B model as judge is only a helper, calibrated against human labels.

## Alternatives considered

- Relying on LLM-as-judge alone with a small model: unreliable.

## Consequences

Evaluation becomes a CI quality gate.
