from collections.abc import Mapping, Sequence

from hr_assistant.domain.evaluation.cases import EvalCase
from hr_assistant.domain.evaluation.metrics import RetrievedChunk, evidence_matches


def find_dataset_problems(
    cases: Sequence[EvalCase], chunks: Mapping[tuple[str, int], Sequence[str]]
) -> list[str]:
    """Check that the golden dataset agrees with the corpus, so that a failing case means a
    retrieval problem and not a typo in the dataset.

    `chunks` maps (document_key, version_number) to the normalized chunk texts of that version.
    """
    problems: list[str] = []
    known_documents = {key for key, _ in chunks}
    for case in cases:
        for key in case.forbidden_documents:
            if key not in known_documents:
                problems.append(f"{case.id}: forbidden document '{key}' does not exist")
        for evidence in case.expected:
            if evidence.document_key not in known_documents:
                problems.append(f"{case.id}: document '{evidence.document_key}' does not exist")
                continue
            candidates = [
                (version, texts)
                for (key, version), texts in chunks.items()
                if key == evidence.document_key
                and (evidence.version is None or evidence.version == version)
            ]
            if not candidates:
                problems.append(
                    f"{case.id}: '{evidence.document_key}' has no version {evidence.version}"
                )
                continue
            found = any(
                evidence_matches(
                    evidence, RetrievedChunk(evidence.document_key, version, "", text, 0.0)
                )
                for version, texts in candidates
                for text in texts
            )
            if not found:
                problems.append(
                    f"{case.id}: evidence not found in any chunk of {evidence.document_key}: "
                    f"'{evidence.text}'"
                )
    return problems
