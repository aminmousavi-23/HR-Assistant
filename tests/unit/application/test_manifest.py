import json
from datetime import date
from pathlib import Path

import pytest

from hr_assistant.application.manifest import parse_manifest
from hr_assistant.domain.access import AccessLevel
from hr_assistant.domain.documents import DocType

ROOT = Path(__file__).resolve().parents[3]


def valid_entry(**overrides: object) -> dict[str, object]:
    entry: dict[str, object] = {
        "file": "a.md",
        "document_key": "leave-policy",
        "title": "Leave",
        "doc_type": "policy",
        "department": "HR",
    }
    return entry | overrides


def test_defaults_and_optional_fields() -> None:
    (entry,) = parse_manifest({"documents": [valid_entry()]}, Path("/base"))

    assert entry.path == Path("/base/a.md")
    assert entry.metadata.access_level is AccessLevel.ALL_EMPLOYEES
    assert entry.metadata.allowed_departments == frozenset()
    assert entry.metadata.effective_from is None


def test_all_fields_are_parsed() -> None:
    raw = valid_entry(
        access_level="managers",
        allowed_departments=["HR", "Finance"],
        effective_from="2026-01-01",
        effective_to="2026-12-31",
        version_label="2.0",
    )

    (entry,) = parse_manifest({"documents": [raw]}, Path())

    assert entry.metadata.access_level is AccessLevel.MANAGERS
    assert entry.metadata.allowed_departments == frozenset({"HR", "Finance"})
    assert entry.metadata.effective_from == date(2026, 1, 1)
    assert entry.metadata.doc_type is DocType.POLICY
    assert entry.metadata.version_label == "2.0"


@pytest.mark.parametrize(
    ("data", "message"),
    [
        ({}, "non-empty"),
        ({"documents": []}, "non-empty"),
        ({"documents": [{"file": "a.md"}]}, "entry #1: KeyError"),
        ({"documents": [valid_entry(doc_type="memo")]}, "entry #1: ValueError"),
        ({"documents": [valid_entry(effective_from="01/01/2026")]}, "entry #1"),
        (
            {"documents": [valid_entry(effective_from="2026-02-01", effective_to="2026-01-01")]},
            "before",
        ),
    ],
)
def test_invalid_manifests_are_rejected_with_a_clear_message(
    data: dict[str, object], message: str
) -> None:
    with pytest.raises(ValueError, match=message):
        parse_manifest(data, Path())


def test_the_shipped_sample_manifest_is_valid_and_points_to_existing_files() -> None:
    manifest = ROOT / "samples/corpus/manifest.json"

    entries = parse_manifest(json.loads(manifest.read_text(encoding="utf-8")), manifest.parent)

    assert len(entries) == 7
    assert all(entry.path.exists() for entry in entries)
    keys = [e.document_key for e in entries]
    assert keys.count("leave-policy") == 2  # two versions of one document
