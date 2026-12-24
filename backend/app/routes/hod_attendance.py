"""HOD attendance management APIs backed by imported ERP records.

This router deliberately exposes only fields present in the current schema.
Semester and section filters are not fabricated: the current Student and
Attendance models do not store those attributes.
"""
from io import BytesIO, StringIO
import csv

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import or_

from app.database import SessionLocal
from app.models.attendance import Attendance
from app.models.student import Student
from app.models.subject import Subject
from app.models.user import User
from app.models.attendance_sync import AttendanceSync
from app.routes.hod import classify_student_attendance, get_status
from app.utils.auth_utils import require_role

router = APIRouter(prefix="/hod/attendance", tags=["HOD Attendance Management"])


def _students_query(db):
    return db.query(Student).filter(
        Student.department.in_(["IoT", "Internet of Things"])
    )


def _attendance_for_student(db, student):
    records = db.query(Attendance, Subject).join(
        Subject, Subject.id == Attendance.subject_id
    ).filter(Attendance.student_id == student.id).all()
    return records


def _subject_payload(attendance, subject):
    valid = (attendance.classes_conducted or 0) > 0
    percentage = float(attendance.percentage) if valid and attendance.percentage is not None else None
    return {
        "course_code": subject.code,
        "course_name": subject.name,
        "classes_conducted": attendance.classes_conducted,
        "classes_attended": attendance.classes_attended,
        "attendance_percentage": round(percentage, 2) if percentage is not None else None,
        "status": get_status(percentage) if percentage is not None else "NO DATA",
    }


def _student_payload(db, student):
    user = db.query(User).filter(User.id == student.user_id).first()
    records = _attendance_for_student(db, student)
    subjects = [_subject_payload(a, s) for a, s in records]
    statuses = [item["status"] for item in subjects]
    return {
        "student_id": student.student_id,
        "name": user.name if user else None,
        "year": student.year,
        "department": student.department,
        "overall_attendance": (
            round(
                sum((a.classes_attended or 0) for a, _ in records)
                / sum((a.classes_conducted or 0) for a, _ in records) * 100, 2
            )
            if sum((a.classes_conducted or 0) for a, _ in records) > 0
            else None
        ),
        "attendance_status": classify_student_attendance([a for a, _ in records]),
        "alert_subject_count": statuses.count("ALERT"),
        "moderate_subject_count": statuses.count("MODERATE"),
        "good_subject_count": statuses.count("GOOD"),
        "no_data_subject_count": statuses.count("NO DATA"),
        "subjects": subjects,
    }


def _filtered_students(db, year=None, subject_code=None, search=None, status=None):
    query = _students_query(db)
    if year is not None:
        query = query.filter(Student.year == year)
    if search:
        pattern = f"%{search.strip()}%"
        user_ids = db.query(User.id).filter(User.name.ilike(pattern)).subquery()
        query = query.filter(
            or_(Student.student_id.ilike(pattern), Student.user_id.in_(user_ids))
        )
    students = query.order_by(Student.student_id.asc()).all()
    result = []
    for student in students:
        payload = _student_payload(db, student)
        if subject_code and not any(
            item["course_code"].casefold() == subject_code.casefold()
            for item in payload["subjects"]
        ):
            continue
        if status and payload["attendance_status"] != status:
            continue
        if subject_code:
            payload["subjects"] = [
                item for item in payload["subjects"]
                if item["course_code"].casefold() == subject_code.casefold()
            ]
        result.append(payload)
    result.sort(key=lambda x: (
        -x["alert_subject_count"],
        -x["moderate_subject_count"],
        x["student_id"],
    ))
    return result


@router.get("/filters")
def attendance_filter_options(current_user=Depends(require_role("hod"))):
    db = SessionLocal()
    try:
        students = _students_query(db).all()
        student_ids = [s.id for s in students]
        years = sorted({s.year for s in students if s.year is not None})
        subjects = []
        if student_ids:
            rows = db.query(Subject.code, Subject.name).join(
                Attendance, Attendance.subject_id == Subject.id
            ).filter(Attendance.student_id.in_(student_ids)).distinct().order_by(Subject.code).all()
            subjects = [{"course_code": code, "course_name": name} for code, name in rows]
        return {
            "academic_years": years,
            "semesters": [],
            "sections": [],
            "subjects": subjects,
            "unsupported_filters": {
                "semester": "The current database does not store semester on attendance records.",
                "section": "The current Student model does not store section."
            }
        }
    finally:
        db.close()


@router.get("/dashboard")
def attendance_dashboard(current_user=Depends(require_role("hod"))):
    db = SessionLocal()
    try:
        students = _filtered_students(db)
        history = db.query(AttendanceSync).filter(
            AttendanceSync.status.in_(["SUCCESS", "PARTIAL"])
        ).order_by(AttendanceSync.uploaded_at.desc()).first()
        counts = {
            "total_students": len(students),
            "alert_students": sum(x["attendance_status"] == "ALERT" for x in students),
            "moderate_students": sum(x["attendance_status"] == "MODERATE" for x in students),
            "good_students": sum(x["attendance_status"] == "GOOD" for x in students),
            "no_data_students": sum(x["attendance_status"] == "NO DATA" for x in students),
            "risk_students": sum(x["alert_subject_count"] + x["moderate_subject_count"] > 0 for x in students),
        }
        return {
            "department": "Internet of Things",
            "summary": counts,
            "data_freshness": {
                "status": "NO DATA" if not history else history.status,
                "filename": history.filename if history else None,
                "uploaded_at": history.uploaded_at.isoformat() if history and history.uploaded_at else None,
                "uploaded_by_user_id": history.uploaded_by if history else None,
            },
        }
    finally:
        db.close()


@router.get("/students")
def attendance_students(
    year: int | None = Query(default=None, ge=1, le=8),
    subject_code: str | None = Query(default=None, max_length=50),
    search: str | None = Query(default=None, max_length=100),
    status: str | None = Query(default=None, pattern="^(ALERT|MODERATE|GOOD|NO DATA)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    current_user=Depends(require_role("hod")),
):
    db = SessionLocal()
    try:
        rows = _filtered_students(db, year, subject_code, search, status)
        total = len(rows)
        start = (page - 1) * page_size
        return {
            "total": total,
            "page": page,
            "page_size": page_size,
            "students": rows[start:start + page_size],
        }
    finally:
        db.close()


@router.get("/students/{student_id}")
def attendance_student_detail(
    student_id: str,
    current_user=Depends(require_role("hod")),
):
    db = SessionLocal()
    try:
        student = _students_query(db).filter(Student.student_id == student_id).first()
        if not student:
            raise HTTPException(status_code=404, detail="Student not found in the IoT department")
        return _student_payload(db, student)
    finally:
        db.close()


@router.get("/reports/{report_type}")
def download_attendance_report(
    report_type: str,
    format: str = Query(default="xlsx", pattern="^(xlsx|csv)$"),
    year: int | None = Query(default=None, ge=1, le=8),
    subject_code: str | None = Query(default=None, max_length=50),
    current_user=Depends(require_role("hod")),
):
    if report_type not in {"complete", "risk"}:
        raise HTTPException(status_code=400, detail="Report type must be complete or risk")
    db = SessionLocal()
    try:
        students = _filtered_students(db, year=year, subject_code=subject_code)
        rows = []
        for student in students:
            for subject in student["subjects"]:
                if report_type == "risk" and subject["status"] not in {"ALERT", "MODERATE"}:
                    continue
                rows.append({
                    "Student ID": student["student_id"],
                    "Student Name": student["name"],
                    "Academic Year": student["year"],
                    "Department": student["department"],
                    "Course Code": subject["course_code"],
                    "Course Title": subject["course_name"],
                    "Classes Conducted": subject["classes_conducted"],
                    "Classes Attended": subject["classes_attended"],
                    "Attendance Percentage": subject["attendance_percentage"],
                    "Status": subject["status"],
                })
        frame = pd.DataFrame(rows, columns=[
            "Student ID", "Student Name", "Academic Year", "Department",
            "Course Code", "Course Title", "Classes Conducted",
            "Classes Attended", "Attendance Percentage", "Status",
        ])
        filename = f"{report_type}_attendance_report"
        if format == "csv":
            output = StringIO()
            frame.to_csv(output, index=False)
            content = output.getvalue().encode("utf-8-sig")
            media_type = "text/csv"
            filename += ".csv"
        else:
            output = BytesIO()
            with pd.ExcelWriter(output, engine="openpyxl") as writer:
                frame.to_excel(writer, index=False, sheet_name="Attendance")
                sheet = writer.sheets["Attendance"]
                sheet.freeze_panes = "A2"
                sheet.auto_filter.ref = sheet.dimensions
                for column_cells in sheet.columns:
                    width = min(max(len(str(cell.value or "")) for cell in column_cells) + 2, 42)
                    sheet.column_dimensions[column_cells[0].column_letter].width = width
                for cell in sheet[1]:
                    cell.font = cell.font.copy(bold=True)
                for row_index in range(2, sheet.max_row + 1):
                    sheet.cell(row_index, 9).number_format = "0.00"
            content = output.getvalue()
            media_type = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            filename += ".xlsx"
        return StreamingResponse(
            iter([content]),
            media_type=media_type,
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )
    finally:
        db.close()
