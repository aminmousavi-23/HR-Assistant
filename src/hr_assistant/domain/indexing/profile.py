import hashlib
import re
from dataclasses import dataclass


def _slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")


@dataclass(frozen=True, slots=True)
class IndexProfile:
    """Everything that changes the vectors stored in the index. A different profile means a
    different collection, so two embedding models (or normalizer versions) can be compared side by
    side and re-indexing can switch over without downtime (ADR-008, ADR-022)."""

    embedding_model: str
    dimensions: int
    normalizer_version: str
    tokenizer_version: str

    @property
    def fingerprint(self) -> str:
        raw = "|".join(
            (
                self.embedding_model,
                str(self.dimensions),
                self.normalizer_version,
                self.tokenizer_version,
            )
        )
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:8]

    @property
    def collection_name(self) -> str:
        return f"hr_chunks_{_slug(self.embedding_model)}_d{self.dimensions}_{self.fingerprint}"
