# ADR-23: Version activation with validity windows

- Status: Accepted
- Date: 2026-11-17

## Context

Policies change over time. UC4 requires the version in force today, and a policy scheduled for next year must not replace the current one early. A simple 'newest wins' flag cannot express that.

## Decision

Every active version has a validity window [effective_from, effective_to]. Activating version N sets N.effective_from to its upload day if none was given, and closes the previous version's window the day before N starts (or supersedes it completely if N starts earlier or at the same time). A version whose window already ended becomes `superseded`. Search filters on `status = active` AND the window contains today, inside the vector query. This logic is a pure domain function (`plan_activation`).

## Alternatives considered

- A single `is_latest` flag: breaks for future-dated versions and for as-of-date questions.
- Deleting old versions from the index: loses history and makes rollback expensive.
- Filtering dates only in application code after retrieval: leaks expired text and wastes retrieval slots.

## Consequences

Searches are date-aware by construction. The clock is UTC; a deployment in another timezone may see a one-day offset around midnight. The database commit happens before the index payload is updated; a crash between the two is repaired by re-running the index command.
