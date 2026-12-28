"""Counsellor attendance views restricted to explicitly assigned students.

All official percentages are calculated from class counts in Python. The LLM is
not involved in attendance calculations or risk classification.
"""
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models.attendance import Attendance
from app.models.counsellor import Counsellor
from app.models.student import Student
from app.models.student_counsellor_assignment import StudentCounsellorAssignment
from app.models.subject import Subject
from app.models.user import User
from app.utils.auth_utils import require_role

router = APIRouter(prefix="/counsellor/attendance", tags=["Counsellor Attendance"])


def attendance_percentage(attended: int, conducted: int) -> Optional[float]:
    if conducted <= 0 or attended < 0 or attended > conducted:
        return None
    return attended * 100.0 / conducted


def subject_status(percentage: Optional[float]) -> str:
    if percentage is None:
        return "NO DATA"
    if percentage < 75:
        return "ALERT"
    if percentage <= 85:
        return "MODERATE"
    return "GOOD"


def student_status(subjects: list[dict]) -> str:
    valid = [item["attendance_percentage"] for item in subjects
             if item["attendance_percentage"] is not None]
    if not valid:
        return "NO DATA"
    if any(value < 75 for value in valid):
        return "ALERT"
    if any(value <= 85 for value in valid):
        return "MODERATE"
    return "GOOD"


def is_risk_student(subjects: list[dict]) -> bool:
    """Risk includes every valid subject at or below the 85% attention boundary."""
    return any(
        item["attendance_percentage"] is not None
        and item["attendance_percentage"] <= 85
        for item in subjects
    )


def _context(db: Session, current_user: dict):
    user = db.query(User).filter(User.user_id == current_user["user_id"]).first()
    if not user:
        raise HTTPException(status_code=401, detail="Account not found")
    counsellor = db.query(Counsellor).filter(Counsellor.user_id == user.id).first()
    if not counsellor:
        raise HTTPException(status_code=403, detail="Counsellor profile not found")
    return user, counsellor


def _assigned_students(db: Session, counsellor_id: int):
    return (
        db.query(Student, User)
        .join(User, User.id == Student.user_id)
        .join(StudentCounsellorAssignment,
              StudentCounsellorAssignment.student_id == Student.id)
        .filter(StudentCounsellorAssignment.counsellor_id == counsellor_id)
    )


def _subject_rows(db: Session, student_id: int):
    records = (
        db.query(Attendance, Subject)
        .join(Subject, Subject.id == Attendance.subject_id)
        .filter(Attendance.student_id == student_id)
        .order_by(Subject.code.asc())
        .all()
    )
    rows = []
    for attendance, subject in records:
        pct = attendance_percentage(
            attendance.classes_attended, attendance.classes_conducted
        )
        rows.append({
            "subject_id": subject.id,
            "subject_code": subject.code,
            "subject_name": subject.name,
            "classes_conducted": attendance.classes_conducted,
            "classes_attended": attendance.classes_attended,
            "attendance_percentage": round(pct, 2) if pct is not None else None,
            "status": subject_status(pct),
        })
    return rows


def _student_payload(db: Session, student: Student, user: User):
    subjects = _subject_rows(db, student.id)
    counts = {key: sum(1 for row in subjects if row["status"] == key)
              for key in ("ALERT", "MODERATE", "GOOD", "NO DATA")}
    conducted = sum(row["classes_conducted"] for row in subjects
                    if row["attendance_percentage"] is not None)
    attended = sum(row["classes_attended"] for row in subjects
                   if row["attendance_percentage"] is not None)
    overall = attendance_percentage(attended, conducted)
    return {
        "student_record_id": student.id,
        "student_id": student.student_id,
        "name": user.name,
        "department": student.department,
        "year": student.year,
        "overall_attendance": round(overall, 2) if overall is not None else None,
        "status": student_status(subjects),
        "alert_subjects": counts["ALERT"],
        "moderate_subjects": counts["MODERATE"],
        "good_subjects": counts["GOOD"],
        "no_data_subjects": counts["NO DATA"],
        "risk_student": is_risk_student(subjects),
    }


@router.get("/dashboard")
def counsellor_attendance_dashboard(
    current_user=Depends(require_role("counsellor")),
):
    db = SessionLocal()
    try:
        _, counsellor = _context(db, current_user)
        assigned = _assigned_students(db, counsellor.id).all()
        students = [_student_payload(db, student, user) for student, user in assigned]
        return {
            "counsellor": counsellor.department,
            "total_students": len(students),
            "alert_students": sum(x["status"] == "ALERT" for x in students),
            "moderate_students": sum(x["status"] == "MODERATE" for x in students),
            "good_students": sum(x["status"] == "GOOD" for x in students),
            "no_data_students": sum(x["status"] == "NO DATA" for x in students),
            "risk_students": sum(x["risk_student"] for x in students),
            "students": students,
        }
    finally:
        db.close()


@router.get("/students")
def counsellor_attendance_students(
    search: Optional[str] = Query(default=None, max_length=100),
    year: Optional[int] = Query(default=None, ge=1, le=8),
    status: Optional[str] = Query(default=None, pattern="^(ALERT|MODERATE|GOOD|NO DATA)$"),
    subject_code: Optional[str] = Query(default=None, max_length=40),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user=Depends(require_role("counsellor")),
):
    db = SessionLocal()
    try:
        _, counsellor = _context(db, current_user)
        query = _assigned_students(db, counsellor.id)
        if year is not None:
            query = query.filter(Student.year == year)
        if search:
            query = query.filter(
                (Student.student_id.ilike(f"%{search}%"))
                | (User.name.ilike(f"%{search}%"))
            )
        assigned = query.order_by(Student.student_id.asc()).all()
        payloads = []
        for student, user in assigned:
            rows = _subject_rows(db, student.id)
            if subject_code and not any(
                row["subject_code"].lower() == subject_code.lower() for row in rows
            ):
                continue
            item = _student_payload(db, student, user)
            if status and item["status"] != status:
                continue
            if subject_code:
                item["subjects"] = [
                    row for row in rows
                    if row["subject_code"].lower() == subject_code.lower()
                ]
            payloads.append(item)
        total = len(payloads)
        start = (page - 1) * page_size
        return {
            "items": payloads[start:start + page_size],
            "total": total,
            "page": page,
            "page_size": page_size,
            "pages": (total + page_size - 1) // page_size,
        }
    finally:
        db.close()


@router.get("/students/{student_id}")
def counsellor_attendance_student_detail(
    student_id: str,
    current_user=Depends(require_role("counsellor")),
):
    db = SessionLocal()
    try:
        _, counsellor = _context(db, current_user)
        record = (
            db.query(Student, User)
            .join(User, User.id == Student.user_id)
            .join(StudentCounsellorAssignment,
                  StudentCounsellorAssignment.student_id == Student.id)
            .filter(
                Student.student_id == student_id,
                StudentCounsellorAssignment.counsellor_id == counsellor.id,
            )
            .first()
        )
        if not record:
            raise HTTPException(status_code=404, detail="Assigned student not found")
        student, user = record
        payload = _student_payload(db, student, user)
        payload["subjects"] = _subject_rows(db, student.id)
        return payload
    finally:
        db.close()
