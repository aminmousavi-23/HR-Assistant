"""Application layer: use cases and the ports (interfaces) they depend on.

Rules for this package:
- May import from hr_assistant.domain only.
- Talks to the outside world exclusively through Protocols in `ports/`.
- Never imports FastAPI, pydantic-settings, database or HTTP clients.
"""
