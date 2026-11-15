# ADR-010: Chunk-level access control enforced at retrieval

- Status: Accepted
- Date: 2026-11-15

## Context

Role and department restrictions must never leak through search, cache, logs or citations.

## Decision

Each chunk carries `access_level`, `allowed_roles` and `allowed_departments`. The filter is built from the caller's `Principal` and applied inside the index query. A second assertion runs after retrieval. Cache keys include the ACL scope and `content_epoch`.

## Alternatives considered

- One collection per department: explosion of collections and awkward shared documents.
- Filtering after retrieval: leaks and recall loss.

## Consequences

Authorization tests are mandatory in the test suite (zero violations target).
