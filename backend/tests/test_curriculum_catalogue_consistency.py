from types import SimpleNamespace

import pytest

from app.routes.curriculum_mappings import _existing_course_matches


@pytest.mark.parametrize("degree_category, field", [
    ("REGULAR", "regular_credits"),
    ("HONORS", "honors_credits"),
])
def test_matching_catalogue_course_accepts_matching_or_unset_pathway_credits(degree_category, field):
    course = SimpleNamespace(
        course_name="Artificial Intelligence",
        course_category="PE-1",
        regular_credits=4 if field == "regular_credits" else None,
        honors_credits=6 if field == "honors_credits" else None,
    )
    item = {
        "course_name": "Artificial Intelligence",
        "course_category": "PE-1",
        "degree_category": degree_category,
        "credits": getattr(course, field),
    }
    assert _existing_course_matches(course, item)


def test_unset_pathway_credits_can_be_filled_from_verified_mapping():
    course = SimpleNamespace(
        course_name="Artificial Intelligence",
        course_category="PE-1",
        regular_credits=None,
        honors_credits=None,
    )
    item = {
        "course_name": "Artificial Intelligence",
        "course_category": "PE-1",
        "degree_category": "HONORS",
        "credits": 6,
    }
    assert _existing_course_matches(course, item)


@pytest.mark.parametrize("field, value", [
    ("course_name", "Different name"),
    ("course_category", "PE-2"),
    ("regular_credits", 5),
])
def test_catalogue_conflicts_are_rejected(field, value):
    course = SimpleNamespace(
        course_name="Artificial Intelligence",
        course_category="PE-1",
        regular_credits=4,
        honors_credits=None,
    )
    item = {
        "course_name": "Artificial Intelligence",
        "course_category": "PE-1",
        "degree_category": "REGULAR",
        "credits": 4,
    }
    setattr(course, field, value)
    assert not _existing_course_matches(course, item)
