"""Sparse (keyword) vectors for BM25-style retrieval in the vector store.

The store applies the IDF part of BM25 (collection-wide statistics) at query time. We supply the
term-frequency part for documents and a weight of 1 per unique term for queries. Token ids are
stable hashes, so the same word always maps to the same index.
"""

import hashlib
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class SparseVector:
    indices: tuple[int, ...]
    values: tuple[float, ...]

    @property
    def is_empty(self) -> bool:
        return not self.indices


def term_index(token: str) -> int:
    """Stable 32-bit id for a token (Python's built-in hash() changes between processes)."""
    digest = hashlib.blake2b(token.encode("utf-8"), digest_size=4).digest()
    return int.from_bytes(digest, "big")


def sparse_document_vector(
    tokens: Sequence[str], *, k1: float = 1.2, b: float = 0.75, avg_length: float = 120.0
) -> SparseVector:
    """BM25 term-frequency component with length normalization, per unique term."""
    counts = Counter(term_index(token) for token in tokens)
    length_norm = 1 - b + b * (len(tokens) / avg_length)
    pairs = sorted((index, tf * (k1 + 1) / (tf + k1 * length_norm)) for index, tf in counts.items())
    return SparseVector(tuple(i for i, _ in pairs), tuple(v for _, v in pairs))


def sparse_query_vector(tokens: Sequence[str]) -> SparseVector:
    indices = sorted({term_index(token) for token in tokens})
    return SparseVector(tuple(indices), tuple(1.0 for _ in indices))
