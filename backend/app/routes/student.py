from fastapi import APIRouter, Depends

from app.database import SessionLocal
from app.models.student import Student
from app.models.user import User
from app.models.attendance import Attendance
from app.models.subject import Subject
from app.models.credit_progress import CreditProgress
from app.routes.credit_progress import credit_payload
from app.utils.auth_utils import require_role

router = APIRouter(
    prefix="/student",
    tags=["Student Dashboard"]
)


def get_status(percentage: float):
    # Match the HOD policy: GOOD is strictly above 85%; 75–85% needs attention.
    if percentage > 85:
        return "GOOD"
    if percentage >= 75:
        return "NEEDS ATTENTION"
    return "ALERT"


@router.get("/dashboard")
def student_dashboard(
    current_user=Depends(require_role("student"))
):

    db = SessionLocal()

    try:

        user = db.query(User).filter(
            User.user_id == current_user["user_id"]
        ).first()

        student = db.query(Student).filter(
            Student.user_id == user.id
        ).first()

        attendance_records = db.query(
            Attendance,
            Subject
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
                "classes_attended": attendance.classes_attended,
                "classes_conducted": attendance.classes_conducted,
                "status": get_status(attendance.percentage)
            })

        total_conducted = sum(
            (attendance.classes_conducted or 0)
            for attendance, subject in attendance_records
        )
        total_attended = sum(
            (attendance.classes_attended or 0)
            for attendance, subject in attendance_records
        )
        overall_attendance = (
            (total_attended / total_conducted) * 100
            if total_conducted > 0 else 0
        )

        credits = db.query(CreditProgress).filter(CreditProgress.student_id == student.id).first()

        return {
            "student_id": student.student_id,
            "name": user.name,
            "department": student.department,
            "year": student.year,
            "credits": credit_payload(credits),
            "overall_attendance": round(
                overall_attendance, 2
            ),
            "overall_status": get_status(
                overall_attendance
            ),
            "subjects": subjects
        }

    finally:
        db.close()