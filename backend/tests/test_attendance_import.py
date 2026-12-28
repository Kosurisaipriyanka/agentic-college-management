import pytest

from app.routes.attendance import (
    ATTENDED_COLUMNS,
    CONDUCTED_COLUMNS,
    validate_class_count_columns,
    validate_attendance_dataframe,
)
from app.routes.message import clean_message_text


def test_attendance_import_requires_count_columns_for_weighted_overall():
    with pytest.raises(ValueError, match="required"):
        validate_class_count_columns(["student_uni_id", "coursecode", "attendance_percentage"])


def test_attendance_import_accepts_matching_lecture_counts():
    validate_class_count_columns(["l_actual_conducted", "l_attended"])


def test_attendance_import_rejects_unmatched_count_columns():
    with pytest.raises(ValueError, match="l_attended"):
        validate_class_count_columns(["l_actual_conducted"])


def test_message_text_is_trimmed_and_empty_text_rejected():
    assert clean_message_text("  Hello parent  ") == "Hello parent"
    with pytest.raises(Exception, match="Message cannot be empty"):
        clean_message_text("   ")



def test_attendance_import_rejects_empty_worksheet():
    import pandas as pd

    frame = pd.DataFrame(columns=["student_uni_id", "coursecode", "attendance_percentage"])
    with pytest.raises(ValueError, match="no data rows"):
        validate_attendance_dataframe(frame)


def test_attendance_import_rejects_blank_only_rows():
    import pandas as pd

    frame = pd.DataFrame([
        {"student_uni_id": None, "coursecode": None, "attendance_percentage": None}
    ])
    with pytest.raises(ValueError, match="no data rows"):
        validate_attendance_dataframe(frame)


def test_attendance_import_reports_missing_columns_before_empty_rows():
    import pandas as pd

    frame = pd.DataFrame(columns=["student_uni_id", "coursecode"])
    with pytest.raises(ValueError, match="attendance_percentage"):
        validate_attendance_dataframe(frame)


def test_attendance_import_accepts_valid_rows():
    import pandas as pd

    frame = pd.DataFrame([{
        "student_uni_id": "2300100001",
        "coursecode": "IOT101",
        "attendance_percentage": 88.5,
    }])
    validate_attendance_dataframe(frame)



def test_attendance_import_rejects_whitespace_only_rows():
    import pandas as pd

    frame = pd.DataFrame([{
        "student_uni_id": "   ",
        "coursecode": " ",
        "attendance_percentage": "",
    }])
    with pytest.raises(ValueError, match="no data rows"):
        validate_attendance_dataframe(frame)
