from app.routes.counsellor_attendance import (
    attendance_percentage,
    subject_status,
    student_status,
    is_risk_student,
)


def test_attendance_percentage_uses_class_counts():
    assert attendance_percentage(17, 20) == 85.0
    assert attendance_percentage(0, 0) is None
    assert attendance_percentage(21, 20) is None
    assert attendance_percentage(-1, 20) is None


def test_subject_status_boundaries():
    assert subject_status(74.99) == "ALERT"
    assert subject_status(75.0) == "MODERATE"
    assert subject_status(85.0) == "MODERATE"
    assert subject_status(85.01) == "GOOD"
    assert subject_status(None) == "NO DATA"


def test_student_status_uses_worst_subject():
    assert student_status([
        {"attendance_percentage": 95.0},
        {"attendance_percentage": 74.0},
    ]) == "ALERT"
    assert student_status([
        {"attendance_percentage": 95.0},
        {"attendance_percentage": 85.0},
    ]) == "MODERATE"
    assert student_status([
        {"attendance_percentage": 90.0},
        {"attendance_percentage": 86.0},
    ]) == "GOOD"
    assert student_status([
        {"attendance_percentage": None},
    ]) == "NO DATA"


def test_risk_student_includes_exactly_85_percent_but_not_above():
    assert is_risk_student([{"attendance_percentage": 85.0}]) is True
    assert is_risk_student([{"attendance_percentage": 85.01}]) is False
    assert is_risk_student([{"attendance_percentage": None}]) is False
