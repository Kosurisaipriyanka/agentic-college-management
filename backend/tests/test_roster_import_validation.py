import pandas as pd
import pytest

from app.routes.roster_import import validate_roster_dataframe


def test_student_roster_rejects_empty_data_rows():
    frame = pd.DataFrame(columns=["student_uni_id", "name", "year"])
    with pytest.raises(ValueError, match="Student roster worksheet contains no data rows"):
        validate_roster_dataframe(frame, {"student_uni_id", "name", "year"}, "Student roster")


def test_subject_roster_rejects_empty_data_rows():
    frame = pd.DataFrame(columns=["coursecode", "course_name", "year"])
    with pytest.raises(ValueError, match="Subject roster worksheet contains no data rows"):
        validate_roster_dataframe(frame, {"coursecode", "course_name", "year"}, "Subject roster")


def test_roster_import_reports_missing_columns_before_empty_rows():
    frame = pd.DataFrame(columns=["student_uni_id", "name"])
    with pytest.raises(ValueError, match="year"):
        validate_roster_dataframe(frame, {"student_uni_id", "name", "year"}, "Student roster")


def test_roster_import_accepts_rows_with_required_columns():
    frame = pd.DataFrame([{"student_uni_id": "2300100001", "name": "Student", "year": "2"}])
    validate_roster_dataframe(frame, {"student_uni_id", "name", "year"}, "Student roster")


def test_roster_import_rejects_worksheet_with_only_blank_rows():
    frame = pd.DataFrame([
        {"student_uni_id": None, "name": None, "year": None},
        {"student_uni_id": None, "name": None, "year": None},
    ])
    with pytest.raises(ValueError, match="no data rows"):
        validate_roster_dataframe(frame, {"student_uni_id", "name", "year"}, "Student roster")



def test_roster_import_rejects_whitespace_only_rows():
    frame = pd.DataFrame([{
        "student_uni_id": " ",
        "name": "   ",
        "year": "",
    }])
    with pytest.raises(ValueError, match="no data rows"):
        validate_roster_dataframe(frame, {"student_uni_id", "name", "year"}, "Student roster")
