"""Deterministic department report built from risk-agent evidence signals."""


def _non_negative_count(value) -> int:
    """Accept only finite, whole, non-negative counts; invalid values contribute zero."""
    import math

    if value is None:
        return 0
    if isinstance(value, bool):
        return 0
    try:
        parsed = float(value)
    except (TypeError, ValueError, OverflowError):
        return 0
    if not math.isfinite(parsed) or parsed < 0 or not parsed.is_integer():
        return 0
    return int(parsed)


def build_department_report(student_risk_rows: list[dict]) -> dict:
    """Aggregate supplied student evidence; do not create scores or academic decisions."""
    by_year = {}
    attendance_counts = {"GOOD": 0, "MODERATE": 0, "ALERT": 0, "NO DATA": 0}
    backlog_students = 0
    backlog_records = 0
    credit_pending = 0
    students_with_signals = 0

    for row in student_risk_rows:
        year_key = str(row.get("year") if row.get("year") is not None else "UNKNOWN")
        year = by_year.setdefault(year_key, {
            "total_students": 0,
            "attendance_good": 0,
            "attendance_moderate": 0,
            "attendance_alert": 0,
            "attendance_no_data": 0,
            "verified_active_backlog_students": 0,
        })
        year["total_students"] += 1

        status = row.get("attendance_status", "NO DATA")
        if status not in attendance_counts:
            status = "NO DATA"
        attendance_counts[status] += 1
        year_key_field = {
            "GOOD": "attendance_good",
            "MODERATE": "attendance_moderate",
            "ALERT": "attendance_alert",
            "NO DATA": "attendance_no_data",
        }[status]
        year[year_key_field] += 1

        backlog_count = _non_negative_count(row.get("verified_active_backlog_count"))
        backlog_records += backlog_count
        if backlog_count:
            backlog_students += 1
            year["verified_active_backlog_students"] += 1

        credits = row.get("credit_progress")
        if not isinstance(credits, dict) or credits.get("status") != "VERIFIED":
            credit_pending += 1
        signals = row.get("signals")
        if isinstance(signals, list) and signals:
            students_with_signals += 1

    return {
        "total_students": len(student_risk_rows),
        "students_with_signals": students_with_signals,
        "attendance_status_counts": attendance_counts,
        "verified_active_backlog_students": backlog_students,
        "verified_active_backlog_records": backlog_records,
        "credit_progress_pending_verification": credit_pending,
        "year_breakdown": by_year,
        "interpretation": [
            "Attendance categories use valid attended/conducted class counts.",
            "Backlog totals include only verified records with ACTIVE status.",
            "Credit progress without verified values is reported as pending, not as a failure.",
            "This report is descriptive and does not determine detention, eligibility, promotion, or graduation.",
        ],
    }
