from fastapi import APIRouter, Depends, HTTPException

from app.database import SessionLocal
from app.models.student import Student
from app.models.user import User
from app.models.attendance import Attendance
from app.models.subject import Subject
from app.models.credit_progress import CreditProgress
from app.routes.credit_progress import credit_payload
from app.routes.hod import attendance_percentage, calculate_overall_attendance
from app.utils.auth_utils import require_role

router = APIRouter(
    prefix="/student",
    tags=["Student Dashboard"]
)


def get_status(percentage: float | None):
    # Match the HOD policy: GOOD is strictly above 85%; 75–85% needs attention.
    if percentage is None:
        return "NO DATA"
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
        if not user:
            raise HTTPException(status_code=404, detail="Student account not found")

        student = db.query(Student).filter(
            Student.user_id == user.id
        ).first()
        if not student:
            raise HTTPException(status_code=404, detail="Student profile not found")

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
                "attendance_percentage": attendance_percentage(attendance),
                "classes_attended": attendance.classes_attended,
                "classes_conducted": attendance.classes_conducted,
                "status": get_status(attendance_percentage(attendance))
            })

        valid_records = [attendance for attendance, _ in attendance_records if attendance_percentage(attendance) is not None]
        overall_attendance = calculate_overall_attendance(valid_records) if valid_records else None

        credits = db.query(CreditProgress).filter(CreditProgress.student_id == student.id).first()

        return {
            "student_id": student.student_id,
            "name": user.name,
            "department": student.department,
            "year": student.year,
            "credits": credit_payload(credits),
            "overall_attendance": round(overall_attendance, 2) if overall_attendance is not None else None,
            "overall_status": get_status(
                overall_attendance
            ),
            "subjects": subjects
        }

    finally:
        db.close()