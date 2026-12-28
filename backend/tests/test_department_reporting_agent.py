from app.agents.department_reporting_agent import build_department_report


def test_department_report_aggregates_verified_signals_by_year():
    report = build_department_report([
        {
            "year": 1,
            "attendance_status": "ALERT",
            "verified_active_backlog_count": 1,
            "credit_progress": {"status": "PENDING_VERIFICATION"},
            "signals": [{"type": "ATTENDANCE_ALERT"}],
        },
        {
            "year": 1,
            "attendance_status": "GOOD",
            "verified_active_backlog_count": 0,
            "credit_progress": {"status": "VERIFIED"},
            "signals": [],
        },
        {
            "year": 2,
            "attendance_status": "NO DATA",
            "verified_active_backlog_count": 0,
            "credit_progress": {"status": "PENDING_VERIFICATION"},
            "signals": [{"type": "ATTENDANCE_NO_DATA"}],
        },
    ])
    assert report["total_students"] == 3
    assert report["attendance_status_counts"] == {
        "GOOD": 1, "MODERATE": 0, "ALERT": 1, "NO DATA": 1
    }
    assert report["verified_active_backlog_students"] == 1
    assert report["verified_active_backlog_records"] == 1
    assert report["credit_progress_pending_verification"] == 2
    assert report["year_breakdown"]["1"]["total_students"] == 2
    assert report["year_breakdown"]["2"]["attendance_no_data"] == 1


def test_department_report_handles_empty_department():
    report = build_department_report([])
    assert report["total_students"] == 0
    assert report["students_with_signals"] == 0
    assert report["verified_active_backlog_records"] == 0


def test_department_report_ignores_invalid_backlog_counts():
    report = build_department_report([
        {
            "year": 1,
            "attendance_status": "GOOD",
            "verified_active_backlog_count": "not-a-number",
            "credit_progress": {"status": "VERIFIED"},
            "signals": [],
        },
        {
            "year": 1,
            "attendance_status": "GOOD",
            "verified_active_backlog_count": -4,
            "credit_progress": {"status": "VERIFIED"},
            "signals": [],
        },
    ])
    assert report["verified_active_backlog_students"] == 0
    assert report["verified_active_backlog_records"] == 0


def test_department_report_handles_missing_or_malformed_optional_evidence():
    report = build_department_report([
        {
            "year": 3,
            "attendance_status": "NO DATA",
            "verified_active_backlog_count": None,
            "credit_progress": "not-a-dictionary",
            "signals": "not-a-list",
        },
        {
            "year": 3,
            "attendance_status": "GOOD",
            "verified_active_backlog_count": 0,
            "credit_progress": None,
            "signals": None,
        },
    ])
    assert report["total_students"] == 2
    assert report["credit_progress_pending_verification"] == 2
    assert report["students_with_signals"] == 0


def test_department_report_ignores_fractional_and_non_finite_backlog_counts():
    report = build_department_report([
        {"year": 2, "verified_active_backlog_count": 1.5},
        {"year": 2, "verified_active_backlog_count": float("nan")},
        {"year": 2, "verified_active_backlog_count": float("inf")},
        {"year": 2, "verified_active_backlog_count": -2},
        {"year": 2, "verified_active_backlog_count": True},
        {"year": 2, "verified_active_backlog_count": "3"},
    ])
    assert report["verified_active_backlog_records"] == 3
    assert report["verified_active_backlog_students"] == 1
