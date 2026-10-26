import pytest

from app.routes.attendance import (
    ATTENDED_COLUMNS,
    CONDUCTED_COLUMNS,
    validate_class_count_columns,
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
