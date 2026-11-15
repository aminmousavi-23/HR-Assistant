"""Interface layer: delivery mechanisms (HTTP API now, worker entrypoints later).

Rules for this package:
- Translates between transport formats and use cases; contains no business logic.
- Receives its use cases through constructor arguments from hr_assistant.bootstrap.
- Must not import from hr_assistant.infrastructure (enforced by import-linter).
"""
