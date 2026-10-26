
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func

from app.database import SessionLocal
from app.models.student import Student
from app.models.user import User
from app.models.counsellor import Counsellor
from app.models.attendance import Attendance
from app.models.subject import Subject
from app.utils.auth_utils import require_role

router = APIRouter(
    prefix="/counsellor",
    tags=["Counsellor Dashboard"]
)


def get_status(percentage: float):
    if percentage >= 85:
        return "GOOD"
    elif percentage >= 75:
        return "NEEDS ATTENTION"
    else:
        return "ALERT"


@router.get("/dashboard")
def counsellor_dashboard(
    current_user=Depends(require_role("counsellor"))
):
    db = SessionLocal()

    try:
        counsellor_user = db.query(User).filter(
            User.user_id == current_user["user_id"]
        ).first()

        if not counsellor_user:
            raise HTTPException(
                status_code=404,
                detail="Counsellor account not found"
            )

        counsellor_profile = db.query(Counsellor).filter(
            Counsellor.user_id == counsellor_user.id
        ).first()
        if not counsellor_profile:
            raise HTTPException(
                status_code=404,
                detail="Counsellor profile not found"
            )

        department = (counsellor_profile.department or "").strip()
        normalized_department = department.lower()
        if normalized_department in ("iot", "internet of things"):
            department_filter = func.lower(Student.department).in_(
                ["iot", "internet of things"]
            )
        else:
            department_filter = (
                func.lower(Student.department) == normalized_department
            )

        # Restrict the dashboard to students assigned to this counsellor's
        # department instead of exposing every IoT student to every counsellor.
        students = db.query(Student).filter(department_filter).all()

        student_list = []

        for student in students:
            student_user = db.query(User).filter(
                User.id == student.user_id
            ).first()

            attendance_records = db.query(
                Attendance, Subject
            ).join(
                Subject,
                Attendance.subject_id == Subject.id
            ).filter(
                Attendance.student_id == student.id
            ).all()

            subjects = []

            for attendance, subject in attendance_records:
                subjects.append({
                    "subject_code": subject.code,
                    "subject_name": subject.name,
                    "attendance_percentage": attendance.percentage,
                    "status": get_status(
                        attendance.percentage
                    )
                })

            # Calculate overall attendance using all subjects
            total_conducted = sum(
                attendance.classes_conducted
                for attendance, subject in attendance_records
            )
            total_attended = sum(
                attendance.classes_attended
                for attendance, subject in attendance_records
            )

            if total_conducted > 0:
                overall = (
                    total_attended / total_conducted
                ) * 100
            else:
                overall = 0

            student_list.append({
                "student_id": student.student_id,
                "name": (
                    student_user.name
                    if student_user else "Unknown"
                ),
                "year": student.year,
                "overall_attendance": round(overall, 2),
                "status": get_status(overall),
                "subjects": subjects
            })

        return {
            "counsellor": counsellor_user.name,
            "department": department,
            "total_students": len(student_list),
            "students": student_list
        }

    finally:
        db.close()
