from types import SimpleNamespace

from app.routes.hod import (
    classify_student_attendance,
    get_status,
    has_subject_below_threshold,
    attendance_percentage,
    calculate_overall_attendance,
)


def record(percentage, conducted=100, attended=None):
    return SimpleNamespace(
        percentage=percentage,
        classes_conducted=conducted,
        classes_attended=percentage if attended is None else attended,
    )


def test_subject_status_boundaries_are_exact():
    assert get_status(74.99) == "ALERT"
    assert get_status(75) == "MODERATE"
    assert get_status(85) == "MODERATE"
    assert get_status(85.01) == "GOOD"


def test_student_classification_uses_worst_subject_and_is_mutually_exclusive():
    assert classify_student_attendance([record(90), record(74.99)]) == "ALERT"
    assert classify_student_attendance([record(90), record(75)]) == "MODERATE"
    assert classify_student_attendance([record(85)]) == "MODERATE"
    assert classify_student_attendance([record(85.01), record(92)]) == "GOOD"


def test_missing_or_zero_conducted_records_are_no_data():
    assert classify_student_attendance([]) == "NO DATA"
    assert classify_student_attendance([record(95, conducted=0)]) == "NO DATA"


def test_risk_is_based_on_any_subject_below_85_not_overall_average():
    records = [record(100), record(80)]
    assert has_subject_below_threshold(records, threshold=85)
    assert not has_subject_below_threshold([record(85), record(92)], threshold=85)


def test_risk_threshold_does_not_round_before_comparison():
    assert has_subject_below_threshold([record(84.999)], threshold=85)
    assert not has_subject_below_threshold([record(85.0)], threshold=85)

def test_parent_and_student_status_match_hod_threshold_boundaries():
    from app.routes.parent import get_status as parent_status
    from app.routes.student import get_status as student_status

    for status in (parent_status, student_status):
        assert status(74.99) == "ALERT"
        assert status(75) == "NEEDS ATTENTION"
        assert status(85) == "NEEDS ATTENTION"
        assert status(85.01) == "GOOD"

def test_counsellor_status_matches_other_dashboard_boundaries():
    from app.routes.counsellor import get_status as counsellor_status

    assert counsellor_status(74.99) == "ALERT"
    assert counsellor_status(75) == "NEEDS ATTENTION"
    assert counsellor_status(85) == "NEEDS ATTENTION"
    assert counsellor_status(85.01) == "GOOD"



def test_classification_uses_class_counts_not_stale_stored_percentage():
    # Stored ERP percentage is retained as source data, but the dashboard
    # follows the approved attended/conducted calculation.
    assert classify_student_attendance([record(40.0, conducted=100, attended=90)]) == "GOOD"
    assert classify_student_attendance([record(99.0, conducted=100, attended=70)]) == "ALERT"
    assert has_subject_below_threshold(
        [record(99.0, conducted=100, attended=80)], threshold=85
    )



def test_all_role_dashboards_use_class_counts_and_show_no_data_consistently():
    from app.routes.parent import get_status as parent_status
    from app.routes.student import get_status as student_status
    from app.routes.counsellor import get_status as counsellor_status

    missing = record(99, conducted=0, attended=0)
    assert attendance_percentage(missing) is None
    for status in (parent_status, student_status, counsellor_status):
        assert status(None) == "NO DATA"
        assert status(85) == "NEEDS ATTENTION"
        assert status(85.01) == "GOOD"


def test_overall_attendance_is_weighted_from_class_counts():
    records = [
        record(10, conducted=10, attended=9),
        record(10, conducted=90, attended=45),
    ]
    assert calculate_overall_attendance(records) == 54.0


def test_overall_attendance_excludes_invalid_class_count_rows():
    records = [
        record(0, conducted=10, attended=8),
        record(0, conducted=10, attended=15),
        record(0, conducted=-5, attended=0),
    ]
    assert calculate_overall_attendance(records) == 80.0


def test_overall_attendance_is_zero_when_no_valid_class_count_rows():
    records = [
        record(90, conducted=0, attended=0),
        record(90, conducted=10, attended=11),
    ]
    assert calculate_overall_attendance(records) == 0.0


def test_hod_attendance_risk_includes_exactly_85_percent():
    from app.routes.hod import has_subject_at_or_below_threshold

    assert has_subject_at_or_below_threshold([record(85, conducted=100, attended=85)]) is True
    assert has_subject_at_or_below_threshold([record(85, conducted=100, attended=86)]) is False
    assert has_subject_at_or_below_threshold([record(85, conducted=0, attended=0)]) is False


def test_hod_low_attendance_helper_uses_strict_below_75_boundary():
    from app.routes.hod import has_subject_below_threshold

    assert has_subject_below_threshold([record(74, conducted=100, attended=74)]) is True
    assert has_subject_below_threshold([record(75, conducted=100, attended=75)]) is False
    assert has_subject_below_threshold([record(90, conducted=0, attended=0)]) is False


def test_hod_risk_subject_count_includes_exactly_85_percent():
    from app.routes.hod import attendance_percentage

    records = [
        record(85, conducted=100, attended=85),
        record(84, conducted=100, attended=84),
        record(86, conducted=100, attended=86),
    ]
    risk_subjects = [
        item for item in records
        if attendance_percentage(item) is not None and attendance_percentage(item) <= 85
    ]
    assert len(risk_subjects) == 2


def test_hod_subject_risk_list_includes_exactly_85_percent():
    from app.routes.hod import attendance_percentage

    records = [
        record(85, conducted=100, attended=85),
        record(84, conducted=100, attended=84),
        record(86, conducted=100, attended=86),
    ]
    risks = [
        item for item in records
        if (percentage := attendance_percentage(item)) is not None and percentage <= 85
    ]
    assert len(risks) == 2
