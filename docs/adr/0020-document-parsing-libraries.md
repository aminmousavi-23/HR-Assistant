# ADR-20: Document parsing libraries, based on measured Persian PDF extraction

- Status: Accepted (supersedes ADR-011)
- Date: 2026-11-17

## Context

ADR-011 planned PyMuPDF and selectolax. PyMuPDF is AGPL-licensed, and Persian PDF extraction is a known risk, so on 2026-11-17 the options were tested on one PDF produced by LibreOffice from a Persian RTL DOCX (DejaVu Sans font, table, digits, ZWNJ). Findings: pdfplumber (pdfminer) returns every Persian line in reversed visual order; pypdf keeps word text but scrambles the order of segments in a line and reverses digit runs; pypdfium2 (PDFium) returns correct logical order and digits but drops ZWNJ and swaps the two letters of the lam-alef ligature (a word like سالانه becomes ساالنه); poppler's pdftotext keeps ZWNJ but needs a native binary and has the same ligature problem. Brackets come out mirrored in several of them.

## Decision

PDF: pypdfium2 (permissive license, pure pip install, correct logical order). Every Persian PDF version gets the warning 'pdf-persian' stored on it. Persian source documents should be supplied as DOCX, Markdown or HTML whenever possible. DOCX: python-docx. Markdown: markdown-it-py. HTML: BeautifulSoup with the standard-library `html.parser` backend (no native dependencies). TXT: UTF-8, UTF-16, then Windows-1256.

## Alternatives considered

- PyMuPDF: AGPL license, and its Persian behavior could not be verified here.
- pdfplumber / pypdf: wrong word order for Persian, measured.
- poppler (pdftotext): extra native binary on Windows and Docker.
- selectolax: faster HTML parsing, but a native dependency we do not need at this scale.
- OCR for scanned PDFs: out of scope; such files fail with a clear error.

## Consequences

Persian PDFs are second-class sources. The golden set (Step 7) includes PDF-derived chunks to measure the loss. A repair step for the lam-alef swap (for example a vocabulary-based fix) is deliberately not implemented yet.
