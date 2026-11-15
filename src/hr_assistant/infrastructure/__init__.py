"""Infrastructure layer: adapters that implement application ports.

Rules for this package:
- May import from hr_assistant.application and hr_assistant.domain.
- This is the only place for third-party clients (SQLAlchemy, Qdrant, Redis, Ollama...).
- Must not import from hr_assistant.interface (enforced by import-linter).
"""
