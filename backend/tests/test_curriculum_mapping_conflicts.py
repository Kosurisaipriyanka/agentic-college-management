from types import SimpleNamespace

import pytest

from app.routes.curriculum_mappings import _existing_mapping_matches


@pytest.fixture
def existing_mapping():
    return SimpleNamespace(
        course_category="PE-1",
        course_name="Artificial Intelligence",
        credits=4,
    )


@pytest.fixture
def incoming_mapping():
    return {
        "course_category": "PE-1",
        "course_name": "Artificial Intelligence",
        "credits": 4,
    }


def test_identical_existing_mapping_is_safe_to_skip(existing_mapping, incoming_mapping):
    assert _existing_mapping_matches(existing_mapping, incoming_mapping)


@pytest.mark.parametrize("field, value", [
    ("course_category", "PE-2"),
    ("course_name", "Different course title"),
    ("credits", 6),
])
def test_changed_existing_mapping_is_a_conflict(existing_mapping, incoming_mapping, field, value):
    incoming_mapping[field] = value
    assert not _existing_mapping_matches(existing_mapping, incoming_mapping)
