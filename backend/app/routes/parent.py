from fastapi import APIRouter, Depends, HTTPException

from app.database import SessionLocal
from app.models.parent import Parent
from app.models.student import Student
from app.models.user import User
from app.models.attendance import Attendance
from app.models.subject import Subject
from app.utils.auth_utils import require_role

router = APIRouter(
    prefix="/parent",
    tags=["Parent Dashboard"]
)


def get_status(percentage: float):
    if percentage >= 85:
        return "GOOD"
    elif percentage >= 75:
        return "NEEDS ATTENTION"
    return "ALERT"


@router.get("/dashboard")
def parent_dashboard(
    current_user=Depends(require_role("parent"))
):
    db = SessionLocal()

    try:
        user = db.query(User).filter(
            User.user_id == current_user["user_id"]
        ).first()

        if not user:
            raise HTTPException(
                status_code=404,
                detail="Parent account not found"
            )

        parent = db.query(Parent).filter(
            Parent.user_id == user.id
        ).first()

        if not parent:
            raise HTTPException(
                status_code=404,
                detail="Parent record not found"
            )

        student = db.query(Student).filter(
            Student.id == parent.student_id
        ).first()

        if not student:
            raise HTTPException(
                status_code=404,
                detail="Student linked to parent not found"
            )

        student_user = db.query(User).filter(
            User.id == student.user_id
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
        total_conducted = 0
        total_attended = 0

        for attendance, subject in attendance_records:
            conducted = attendance.classes_conducted or 0
            attended = attendance.classes_attended or 0
            total_conducted += conducted
            total_attended += attended

            subjects.append({
                "subject_code": subject.code,
                "subject_name": subject.name,
                "attendance_percentage": attendance.percentage,
                "status": get_status(attendance.percentage)
            })

        # Use total classes attended / total classes conducted, not a simple
        # average of subject percentages. This matches the student and HOD
        # dashboards when subjects have different numbers of classes.
        overall_attendance = (
            total_attended / total_conducted * 100
            if total_conducted > 0 else 0
        )

        return {
            "student_id": student.student_id,
            "student_name": student_user.name if student_user else "Unknown",
            "overall_attendance": round(overall_attendance, 2),
            "overall_status": get_status(overall_attendance),
            "subjects": subjects
        }

    finally:
        db.close()
