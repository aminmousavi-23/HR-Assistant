from datetime import date

from qdrant_client import models

from hr_assistant.domain.access import ALL_DEPARTMENTS, Principal, normalize_department


def access_filter(principal: Principal, today: date) -> models.Filter:
    """The retrieval-time access rule (ADR-010). It mirrors `domain.access.can_read` plus the
    version status and validity window, and is applied inside every sub-query of the search."""
    today_ordinal = today.toordinal()
    return models.Filter(
        must=[
            models.FieldCondition(key="status", match=models.MatchValue(value="active")),
            models.FieldCondition(
                key="allowed_roles", match=models.MatchValue(value=principal.role.value)
            ),
            models.FieldCondition(
                key="allowed_departments",
                match=models.MatchAny(
                    any=[ALL_DEPARTMENTS, normalize_department(principal.department)]
                ),
            ),
            models.FieldCondition(key="effective_from_ord", range=models.Range(lte=today_ordinal)),
            models.FieldCondition(key="effective_to_ord", range=models.Range(gte=today_ordinal)),
        ]
    )


def by_field(key: str, value: str) -> models.Filter:
    return models.Filter(
        must=[models.FieldCondition(key=key, match=models.MatchValue(value=value))]
    )
