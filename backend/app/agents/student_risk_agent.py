"""Explainable risk signals built only from verified academic records."""
from app.models.attendance import Attendance
from app.models.backlog_history import BacklogHistory
from app.models.credit_progress import CreditProgress
from app.routes.hod import attendance_percentage, classify_student_attendance
from app.routes.credit_progress import credit_payload


def assess_student_risk(db, student) -> dict:
    attendance_records = db.query(Attendance).filter(
        Attendance.student_id == student.id
    ).all()
    percentages = [
        attendance_percentage(record)
        for record in attendance_records
        if attendance_percentage(record) is not None
    ]
    attendance_status = classify_student_attendance(attendance_records)

    backlog_records = db.query(BacklogHistory).filter(
        BacklogHistory.student_id == student.id,
    ).all()
    verified_active_backlogs = [
        item for item in backlog_records
        if item.is_verified is True and item.status == "ACTIVE"
    ]

    credit_record = db.query(CreditProgress).filter(
        CreditProgress.student_id == student.id
    ).first()
    credits = credit_payload(credit_record)

    signals = []
    if attendance_status == "ALERT":
        signals.append({
            "type": "ATTENDANCE_ALERT",
            "severity": "HIGH",
            "message": "At least one valid subject attendance is below 75%.",
        })
    elif attendance_status == "MODERATE":
        signals.append({
            "type": "ATTENDANCE_MODERATE",
            "severity": "MEDIUM",
            "message": "At least one valid subject attendance is between 75% and 85%, inclusive.",
        })
    elif attendance_status == "NO DATA":
        signals.append({
            "type": "ATTENDANCE_NO_DATA",
            "severity": "UNKNOWN",
            "message": "No valid attendance class-count data is available.",
        })

    if verified_active_backlogs:
        signals.append({
            "type": "VERIFIED_ACTIVE_BACKLOG",
            "severity": "HIGH",
            "count": len(verified_active_backlogs),
            "message": "Verified active backlog records exist.",
        })

    if credits.get("status") != "VERIFIED":
        signals.append({
            "type": "CREDIT_PROGRESS_UNVERIFIED",
            "severity": "UNKNOWN",
            "message": "Credit progress is pending verification; no credit-risk conclusion is made.",
        })

    return {
        "student_id": student.student_id,
        "attendance_status": attendance_status,
        "valid_subject_count": len(percentages),
        "verified_active_backlog_count": len(verified_active_backlogs),
        "credit_progress": credits,
        "signals": signals,
        "note": "Signals are evidence indicators, not an automated academic decision. Missing or unverified data is never treated as failure.",
    }
