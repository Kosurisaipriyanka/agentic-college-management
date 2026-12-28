import pytest
from fastapi import HTTPException

from app.routes.academic_courses import normalize_course_text_fields


def test_course_text_fields_are_trimmed():
    payload = {
        "course_name": "  Artificial Intelligence  ",
        "course_category": " PE-1 ",
        "course_type": " HONORS ",
        "prerequisites": "  Python basics  ",
    }
    assert normalize_course_text_fields(payload) == {
        "course_name": "Artificial Intelligence",
        "course_category": "PE-1",
        "course_type": "HONORS",
        "prerequisites": "Python basics",
    }


@pytest.mark.parametrize("value", ["", "   "])
def test_blank_course_name_is_rejected(value):
    with pytest.raises(HTTPException) as exc:
        normalize_course_text_fields({"course_name": value})
    assert exc.value.status_code == 422
