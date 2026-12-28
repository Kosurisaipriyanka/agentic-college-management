from app.routes.academic_courses import normalize_course_code


def test_course_code_is_trimmed_and_uppercased_before_duplicate_check():
    assert normalize_course_code("  iot101 ") == "IOT101"
    assert normalize_course_code("IOT101") == "IOT101"
