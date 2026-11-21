# ADR-011: Parsers behind a DocumentParser port

- Status: Superseded by [ADR-020](0020-document-parsing-libraries.md)
- Date: 2026-11-15

## Context

Inputs: PDF, DOCX, Markdown, HTML, TXT; Persian PDFs often have extraction quirks.

## Decision

PyMuPDF, python-docx, markdown-it-py and selectolax adapters behind `DocumentParser`, followed by Unicode normalization. Docling can be an optional adapter.

## Alternatives considered

- Unstructured or Docling by default: heavy on CPU and memory.

## Consequences

Persian extraction quirks are covered by tests on the synthetic corpus.
