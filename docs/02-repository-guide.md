# 02 - Repository Guide

## Layout

```
hr-assistant/
├── pyproject.toml            dependencies, tool configuration, architecture contracts
├── uv.lock                   exact resolved versions (commit it)
├── Dockerfile                API image (full app compose arrives in Step 13)
├── docker-compose.yml        local infrastructure: PostgreSQL, Qdrant, Redis
├── alembic.ini + migrations/ database migrations
├── docs/                     requirements, architecture, ADRs, this guide
├── samples/corpus/           eight sample documents + manifest.json (all five formats)
├── eval/                     golden dataset (v0.jsonl) and metric thresholds
├── src/hr_assistant/
│   ├── domain/               pure rules: text/, documents/, indexing/, evaluation/, access
│   ├── application/
│   │   ├── ports/            Protocols the application needs  (grows every step)
│   │   └── use_cases/        one class per action
│   ├── infrastructure/       adapters implementing ports
│   │   ├── postgres/         engine, ORM models, probe
│   │   ├── redis/ qdrant/ ollama/   clients and probes
│   │   ├── parsers/ storage/ file parsers and the blob store
│   │   ├── ollama/ qdrant/  embedder, hybrid index, payload and filters
│   │   └── queue/            Taskiq broker and job queue
│   ├── interface/
│   │   ├── api/              FastAPI app, routers, schemas
│   │   └── worker/           background task handlers
│   ├── config/               typed settings and logging
│   └── bootstrap/            composition root (container, asgi, worker, smoke_queue)
└── tests/
    ├── unit/                 no I/O, fakes only
    └── integration/          real wiring or real services
```

## The dependency rule

`bootstrap` -> (`interface` | `infrastructure`) -> `application` -> `domain`.
`domain` and `application` never import FastAPI, pydantic-settings or any client library.
Run `uv run poe arch` to check; CI will run it too.

## How to add a new capability (the recipe used in every later step)

1. Model the concept in `domain/` if it is a business concept.
2. Define the port as a Protocol in `application/ports/`.
3. Write the use case in `application/use_cases/` against the port, with unit tests using a fake.
4. Implement the adapter in `infrastructure/` and test it (integration test when it needs a service).
5. Wire it in `bootstrap/container.py`.
6. Expose it in `interface/` (API route or worker task).

The `Clock` port, `SystemClock` adapter and `CheckReadiness` use case in this repository are a complete
working example of steps 2-6.

## Conventions

- English for code, comments, docs and commit messages (Conventional Commits, for example `feat: add chunker`).
- Type hints everywhere; `mypy --strict` must pass.
- Settings come only from `HR_*` environment variables (see `.env.example`); secrets never enter git.
- Tests: unit tests use fakes, never the network. Mark real-wiring tests with `@pytest.mark.integration`.
