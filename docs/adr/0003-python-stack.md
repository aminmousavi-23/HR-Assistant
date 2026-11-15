# ADR-003: Python 3.12+ with FastAPI, Pydantic v2, SQLAlchemy 2 (async), Alembic, uv

- Status: Accepted
- Date: 2026-11-15

## Context

The AI and Persian NLP ecosystem (for example Hazm, which needs Python 3.12+) lives in Python.

## Decision

Python 3.12+, FastAPI, Pydantic v2, SQLAlchemy 2 async, Alembic, uv for environments and lock files, ruff, mypy, pytest. Exact versions are pinned by `uv.lock`.

## Alternatives considered

- .NET: the author's strength, but the NLP and AI tooling is weaker and the project goal is the Python AI stack.
- Django: heavier and less async-friendly for this workload.

## Consequences

Type hints and strict mypy are mandatory to keep the codebase safe.
