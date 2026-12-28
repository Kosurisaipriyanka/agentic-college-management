from fastapi import APIRouter, Depends, HTTPException, Query

from app.database import SessionLocal
from app.models.parent import Parent
from app.models.parent_student_link import ParentStudentLink
from app.models.student import Student
from app.models.user import User
from app.models.attendance import Attendance
from app.models.subject import Subject
from app.models.credit_progress import CreditProgress
from app.routes.credit_progress import credit_payload
from app.routes.hod import attendance_percentage, calculate_overall_attendance
from app.utils.auth_utils import require_role

router = APIRouter(
    prefix="/parent",
    tags=["Parent Dashboard"]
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


@router.get("/children")
def parent_children(current_user=Depends(require_role("parent"))):
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.user_id == current_user["user_id"]).first()
        parent = db.query(Parent).filter(Parent.user_id == user.id).first() if user else None
        if not parent:
            raise HTTPException(status_code=404, detail="Parent record not found")
        linked_ids = {row.student_id for row in db.query(ParentStudentLink).filter(
            ParentStudentLink.parent_id == parent.id
        ).all()}
        linked_ids.add(parent.student_id)
        rows = db.query(Student, User).join(User, User.id == Student.user_id).filter(
            Student.id.in_(linked_ids)
        ).order_by(Student.student_id).all()
        return {"children": [{
            "student_id": student.student_id, "name": student_user.name,
            "is_primary": student.id == parent.student_id,
            "department": student.department, "year": student.year
        } for student, student_user in rows]}
    finally:
        db.close()


@router.get("/dashboard")
def parent_dashboard(
    student_id: str | None = Query(default=None),
    current_user=Depends(require_role("parent"))
):

    db = SessionLocal()

    try:

        # Find parent account
        user = db.query(User).filter(
            User.user_id == current_user["user_id"]
        ).first()
        if not user:
            raise HTTPException(status_code=404, detail="Parent account not found")

        parent = db.query(Parent).filter(
            Parent.user_id == user.id
        ).first()

        if not parent:
            raise HTTPException(
                status_code=404,
                detail="Parent record not found"
            )

        # Resolve the requested child only from this parent's verified links.
        linked_ids = {parent.student_id}
        linked_ids.update(
            row.student_id for row in db.query(ParentStudentLink).filter(
                ParentStudentLink.parent_id == parent.id
            ).all()
        )
        if student_id:
            student = db.query(Student).filter(
                Student.student_id == student_id.strip(),
                Student.id.in_(linked_ids)
            ).first()
            if not student:
                raise HTTPException(status_code=404, detail="Student is not linked to this parent")
        else:
            student = db.query(Student).filter(Student.id == parent.student_id).first()

        if not student:
            raise HTTPException(status_code=404, detail="Student linked to parent not found")

        # Student user information
        student_user = db.query(User).filter(
            User.id == student.user_id
        ).first()

        # Attendance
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
            "student_name": student_user.name,
            "credits": credit_payload(credits),
            "overall_attendance": round(overall_attendance, 2) if overall_attendance is not None else None,
            "overall_status": get_status(
                overall_attendance
            ),
            "subjects": subjects
        }

    finally:
        db.close()