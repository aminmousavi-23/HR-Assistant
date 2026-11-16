"""Domain layer: business entities and rules (Document, Chunk, Principal, AccessPolicy...).

Rules for this package:
- Pure Python only. No web framework, no database client, no settings, no I/O.
- Must not import from any other hr_assistant layer (enforced by import-linter).

Contents so far: `text/` (Persian/English normalization, tokenization, language detection).
Entities arrive in Step 5.
"""
