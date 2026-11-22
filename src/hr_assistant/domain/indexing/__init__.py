"""Index-related domain rules: profiles, sparse vectors and version activation."""

from hr_assistant.domain.indexing.activation import ActivationPlan, plan_activation
from hr_assistant.domain.indexing.profile import IndexProfile
from hr_assistant.domain.indexing.sparse import (
    SparseVector,
    sparse_document_vector,
    sparse_query_vector,
    term_index,
)

__all__ = [
    "ActivationPlan",
    "IndexProfile",
    "SparseVector",
    "plan_activation",
    "sparse_document_vector",
    "sparse_query_vector",
    "term_index",
]
