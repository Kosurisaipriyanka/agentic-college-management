from fastapi import APIRouter, Depends, HTTPException

from app.database import SessionLocal
from app.models.student import Student
from app.models.user import User
from app.models.counsellor import Counsellor
from app.models.student_counsellor_assignment import StudentCounsellorAssignment
from app.models.attendance import Attendance
from app.models.subject import Subject
from app.models.credit_progress import CreditProgress
from app.routes.credit_progress import credit_payload
from app.routes.hod import attendance_percentage, calculate_overall_attendance
from app.utils.auth_utils import require_role

router = APIRouter(prefix="/counsellor", tags=["Counsellor Dashboard"])


def get_status(percentage: float | None):
    # Match the HOD, parent, and student dashboard boundaries.
    if percentage is None:
        return "NO DATA"
    if percentage > 85:
        return "GOOD"
    if percentage >= 75:
        return "NEEDS ATTENTION"
    return "ALERT"


@router.get("/dashboard")
def counsellor_dashboard(current_user=Depends(require_role("counsellor"))):
    db = SessionLocal()
    try:
        counsellor_user = db.query(User).filter(
            User.user_id == current_user["user_id"]
        ).first()
        if not counsellor_user:
            raise HTTPException(status_code=404, detail="Counsellor not found")

        counsellor = db.query(Counsellor).filter(
            Counsellor.user_id == counsellor_user.id
        ).first()
        if not counsellor:
            raise HTTPException(status_code=404, detail="Counsellor profile not found")

        assignments = db.query(StudentCounsellorAssignment).filter(
            StudentCounsellorAssignment.counsellor_id == counsellor.id
        ).all()
        assigned_ids = [item.student_id for item in assignments]
        students = db.query(Student).filter(Student.id.in_(assigned_ids)).all() if assigned_ids else []

        student_list = []
        for student in students:
            student_user = db.query(User).filter(User.id == student.user_id).first()
            records = db.query(Attendance, Subject).join(
                Subject, Attendance.subject_id == Subject.id
            ).filter(Attendance.student_id == student.id).all()

            subjects = [{
                "subject_code": subject.code,
                "subject_name": subject.name,
                "attendance_percentage": attendance_percentage(attendance),
                "classes_attended": attendance.classes_attended,
                "classes_conducted": attendance.classes_conducted,
                "status": get_status(attendance_percentage(attendance))
            } for attendance, subject in records]

            valid_records = [attendance for attendance, _ in records if attendance_percentage(attendance) is not None]
            overall = calculate_overall_attendance(valid_records) if valid_records else None
            credit_record = db.query(CreditProgress).filter(
                CreditProgress.student_id == student.id
            ).first()
            student_list.append({
                "student_id": student.student_id,
                "credits": credit_payload(credit_record),
                "name": student_user.name if student_user else "Unknown",
                "year": student.year,
                "overall_attendance": round(overall, 2) if overall is not None else None,
                "status": get_status(overall),
                "subjects": subjects
            })

        return {
            "counsellor": counsellor_user.name,
            "department": counsellor.department,
            "total_students": len(student_list),
            "students": student_list
        }
    finally:
        db.close()
