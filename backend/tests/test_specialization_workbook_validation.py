from io import BytesIO

import pytest
from openpyxl import Workbook

from app.routes.student_specializations import _parse as parse_completed_courses
from app.routes.curriculum_mappings import _read_mapping_rows


def workbook_bytes(sheet_name, headers, rows=()):
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = sheet_name
    if headers is not None:
        sheet.append(headers)
        for row in rows:
            sheet.append(row)
    buffer = BytesIO()
    workbook.save(buffer)
    workbook.close()
    return buffer.getvalue()


def test_empty_completed_specialization_sheet_returns_validation_error():
    raw = workbook_bytes("Completed Specialization Courses", None)
    with pytest.raises(ValueError, match="empty"):
        parse_completed_courses("completed.xlsx", raw)


def test_empty_specialization_mapping_sheet_returns_validation_error():
    raw = workbook_bytes("Specialization Courses", None)
    with pytest.raises(ValueError, match="empty"):
        _read_mapping_rows("mapping.xlsx", raw)


def test_non_finite_completed_course_credits_are_reported_as_invalid_rows():
    headers = [
        "Student ID", "Student Name", "Specialization", "Course Category",
        "Course Type", "Course Code", "Course Name", "Grade", "Earned Credits",
        "Category Evidence",
    ]
    raw = workbook_bytes("Completed Specialization Courses", headers, [[
        "STU1", "Student", "AI", "PE-1", "Regular", "CS101", "Course",
        "A", float("inf"), "Source evidence",
    ]])
    rows, errors = parse_completed_courses("completed.xlsx", raw)
    assert rows == []
    assert len(errors) == 1
    assert "Earned Credits must be a positive whole number." in errors[0]["errors"]


def test_non_finite_curriculum_credits_are_reported_as_invalid_rows():
    headers = [
        "Specialization", "Course Category", "Course Code",
        "Course Name", "Course Type", "Credits",
    ]
    raw = workbook_bytes("Specialization Courses", headers, [[
        "AI", "PE-1", "CS101", "Course", "Regular", float("inf"),
    ]])
    rows, errors = _read_mapping_rows("mapping.xlsx", raw)
    assert rows == []
    assert len(errors) == 1
    assert "Credits must be a whole number between 0 and 30." in errors[0]["errors"]
