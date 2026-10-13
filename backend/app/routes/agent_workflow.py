from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.database import SessionLocal
from app.models.student import Student
from app.models.user import User
from app.models.counsellor import Counsellor
from app.models.parent import Parent
from app.models.student_counsellor_assignment import StudentCounsellorAssignment
from app.agents.attendance_agent import build_attendance_summary, draft_parent_message
from app.utils.auth_utils import get_current_user

router = APIRouter(prefix="/agent", tags=["Agentic Attendance Workflow"])

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def authorized_student(db: Session, registration_number: str, actor: dict):
    student = db.query(Student).filter(Student.student_id == registration_number).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")
    role, uid = actor["role"], actor["user_id"]
    if role == "hod":
        return student
    if role == "student" and student.student_id == uid:
        return student
    actor_user = db.query(User).filter(User.user_id == uid).first()
    if role == "parent" and actor_user:
        parent = db.query(Parent).filter(Parent.user_id == actor_user.id).first()
        if parent and parent.student_id == student.id:
            return student
    if role == "counsellor" and actor_user:
        counsellor = db.query(Counsellor).filter(Counsellor.user_id == actor_user.id).first()
        if counsellor:
            assignment = db.query(StudentCounsellorAssignment).filter(
                StudentCounsellorAssignment.student_id == student.id,
                StudentCounsellorAssignment.counsellor_id == counsellor.id
            ).first()
            if assignment:
                return student
    raise HTTPException(status_code=403, detail="Access denied")

@router.get("/attendance/{registration_number}")
def attendance_summary(registration_number: str, actor=Depends(get_current_user), db: Session=Depends(get_db)):
    student = authorized_student(db, registration_number, actor)
    return build_attendance_summary(db, student)

@router.post("/attendance/{registration_number}/draft-parent-message")
def draft_message(registration_number: str, actor=Depends(get_current_user), db: Session=Depends(get_db)):
    if actor["role"] not in {"hod", "counsellor"}:
        raise HTTPException(status_code=403, detail="Only HOD or counsellor can draft parent messages")
    student = authorized_student(db, registration_number, actor)
    summary = build_attendance_summary(db, student)
    draft = draft_parent_message(summary)
    return {"student_id": student.student_id, "verified_summary": summary,
            "message_draft": draft["draft"], "draft_source": draft["source"],
            "approval_required": True, "send_automatically": False, "note": draft["note"]}
