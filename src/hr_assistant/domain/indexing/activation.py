"""Which version of a document is in force, and when.

Every active version has a validity window [effective_from, effective_to]. Activating a new
version closes the window of the previous one the day before the new one starts, so a question
asked today matches exactly one version, and a version scheduled for the future does not remove
the current one early (ADR-023).
"""

from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import date, timedelta

from hr_assistant.domain.documents import DocumentVersion, VersionStatus


@dataclass(frozen=True, slots=True)
class ActivationPlan:
    activated: DocumentVersion
    changed_others: tuple[DocumentVersion, ...]  # only the versions that actually change


def plan_activation(
    version: DocumentVersion, active_versions: Sequence[DocumentVersion], today: date
) -> ActivationPlan:
    start = version.metadata.effective_from or today
    activated = replace(
        version,
        status=VersionStatus.ACTIVE,
        metadata=replace(version.metadata, effective_from=start),
    )
    changed: list[DocumentVersion] = []
    for other in active_versions:
        if other.id == version.id:
            continue
        other_start = other.metadata.effective_from or other.created_at.date()
        if start <= other_start:
            updated = replace(other, status=VersionStatus.SUPERSEDED)  # fully replaced
        else:
            end = start - timedelta(days=1)
            current_end = other.metadata.effective_to
            new_end = end if current_end is None or current_end > end else current_end
            updated = replace(
                other,
                status=VersionStatus.SUPERSEDED if new_end < today else other.status,
                metadata=replace(other.metadata, effective_from=other_start, effective_to=new_end),
            )
        if updated != other:
            changed.append(updated)
    return ActivationPlan(activated, tuple(changed))
