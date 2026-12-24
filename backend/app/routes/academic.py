"""Role-scoped read-only academic records API."""
from fastapi import APIRouter, Depends, HTTPException

from app.database import SessionLocal
from app.models.student import Student
from app.models.user import User
from app.models.parent import Parent
from app.models.parent_student_link import ParentStudentLink
from app.models.counsellor import Counsellor
from app.models.student_counsellor_assignment import StudentCounsellorAssignment
from app.services.academic_records_service import build_student_academic_record
from app.utils.auth_utils import get_current_user, require_role

router = APIRouter(prefix="/academics", tags=["Academic Records"])


def _resolve_student(db, student_id: str, actor: dict):
    student = db.query(Student).filter(Student.student_id == student_id).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")

    role = actor.get("role")
    user = db.query(User).filter(User.user_id == actor.get("user_id")).first()
    if not user:
        raise HTTPException(status_code=401, detail="Account not found")

    if role == "student":
        if student.user_id != user.id:
            raise HTTPException(status_code=403, detail="Access denied")
    elif role == "parent":
        parent = db.query(Parent).filter(Parent.user_id == user.id).first()
        linked = db.query(ParentStudentLink).filter(
            ParentStudentLink.parent_id == (parent.id if parent else -1),
            ParentStudentLink.student_id == student.id,
        ).first()
        if not parent or (parent.student_id != student.id and not linked):
            raise HTTPException(status_code=403, detail="Access denied")
    elif role == "counsellor":
        counsellor = db.query(Counsellor).filter(Counsellor.user_id == user.id).first()
        assignment = db.query(StudentCounsellorAssignment).filter(
            StudentCounsellorAssignment.student_id == student.id,
            StudentCounsellorAssignment.counsellor_id == (counsellor.id if counsellor else -1)
        ).first()
        if not assignment:
            raise HTTPException(status_code=404, detail="Assigned student not found")
    elif role == "hod":
        if student.department not in ("IoT", "Internet of Things"):
            raise HTTPException(status_code=404, detail="Student not found")
    else:
        raise HTTPException(status_code=403, detail="Access denied")
    return student


@router.get("/me")
def my_academic_records(actor=Depends(require_role("student"))):
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.user_id == actor["user_id"]).first()
        student = db.query(Student).filter(Student.user_id == user.id).first() if user else None
        if not student:
            raise HTTPException(status_code=404, detail="Student profile not found")
        return build_student_academic_record(db, student)
    finally:
        db.close()


@router.get("/students/{student_id}")
def student_academic_records(student_id: str, actor=Depends(get_current_user)):
    db = SessionLocal()
    try:
        student = _resolve_student(db, student_id, actor)
        return build_student_academic_record(db, student)
    finally:
        db.close()
