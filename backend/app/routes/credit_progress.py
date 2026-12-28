import json
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.database import SessionLocal
from app.models.student import Student
from app.models.user import User
from app.models.parent import Parent
from app.models.parent_student_link import ParentStudentLink
from app.models.counsellor import Counsellor
from app.models.credit_progress import CreditProgress
from app.models.academic_audit_log import AcademicAuditLog
from app.models.student_counsellor_assignment import StudentCounsellorAssignment
from app.utils.auth_utils import get_current_user, require_role

router = APIRouter(prefix="/credits", tags=["Degree Credit Progress"])
REQUIRED_CREDITS = {"REGULAR": 165, "HONORS": 190}


class CreditProgressUpdate(BaseModel):
    program_type: Literal["REGULAR", "HONORS"]
    completed_credits: int = Field(ge=0, le=190)


def build_credit_audit_log(updater_id, record, student_registration, before, required_credits):
    after = {
        "student_id": student_registration,
        "program_type": record.program_type,
        "completed_credits": record.completed_credits,
        "required_credits": required_credits,
    }
    return AcademicAuditLog(
        actor_user_id=updater_id,
        action="CREATE" if before is None else "UPDATE",
        entity_type="STUDENT_CREDIT_PROGRESS",
        entity_id=record.id,
        reason="HOD verified or updated student degree credit progress.",
        before_json=json.dumps(before) if before is not None else None,
        after_json=json.dumps(after),
    )


def credit_payload(record):
    if not record or record.program_type not in REQUIRED_CREDITS or record.completed_credits is None:
        return {
            "status": "PENDING_VERIFICATION",
            "program_type": None,
            "completed_credits": None,
            "required_credits": None,
            "remaining_credits": None,
            "progress_percentage": None,
            "note": "Program type and completed credits have not been verified."
        }
    required = REQUIRED_CREDITS[record.program_type]
    completed = record.completed_credits
    return {
        "status": "VERIFIED",
        "program_type": record.program_type,
        "completed_credits": completed,
        "required_credits": required,
        "remaining_credits": max(0, required - completed),
        "progress_percentage": round(min(100, completed / required * 100), 2),
        "updated_at": record.updated_at.isoformat() if record.updated_at else None
    }


def authorize_view(db, student, actor):
    role, user_id = actor["role"], actor["user_id"]
    if role == "hod":
        return
    user = db.query(User).filter(User.user_id == user_id).first()
    if not user:
        raise HTTPException(status_code=401, detail="Account not found")
    if role == "student" and student.user_id == user.id:
        return
    if role == "parent":
        parent = db.query(Parent).filter(Parent.user_id == user.id).first()
        if parent:
            if parent.student_id == student.id:
                return
            linked = db.query(ParentStudentLink).filter(
                ParentStudentLink.parent_id == parent.id,
                ParentStudentLink.student_id == student.id
            ).first()
            if linked:
                return
    if role == "counsellor":
        counsellor = db.query(Counsellor).filter(Counsellor.user_id == user.id).first()
        if counsellor:
            assignment = db.query(StudentCounsellorAssignment).filter(
                StudentCounsellorAssignment.student_id == student.id,
                StudentCounsellorAssignment.counsellor_id == counsellor.id
            ).first()
            if assignment:
                return
    raise HTTPException(status_code=403, detail="Access denied")


@router.get("/{registration_number}")
def get_credit_progress(registration_number: str, actor=Depends(get_current_user)):
    db = SessionLocal()
    try:
        student = db.query(Student).filter(Student.student_id == registration_number).first()
        if not student:
            raise HTTPException(status_code=404, detail="Student not found")
        authorize_view(db, student, actor)
        record = db.query(CreditProgress).filter(CreditProgress.student_id == student.id).first()
        return {"student_id": student.student_id, "credits": credit_payload(record)}
    finally:
        db.close()


@router.put("/{registration_number}")
def update_credit_progress(
    registration_number: str,
    data: CreditProgressUpdate,
    actor=Depends(require_role("hod"))
):
    db = SessionLocal()
    try:
        student = db.query(Student).filter(
            Student.student_id == registration_number,
            Student.department.in_(["IoT", "Internet of Things"])
        ).first()
        if not student:
            raise HTTPException(status_code=404, detail="IoT student not found")
        required = REQUIRED_CREDITS[data.program_type]
        if data.completed_credits > required:
            raise HTTPException(
                status_code=400,
                detail=f"Completed credits cannot exceed {required} for {data.program_type}"
            )
        updater = db.query(User).filter(User.user_id == actor["user_id"]).first()
        if not updater:
            raise HTTPException(status_code=401, detail="HOD account not found.")
        record = db.query(CreditProgress).filter(CreditProgress.student_id == student.id).first()
        before = None if record is None else {
            "program_type": record.program_type,
            "completed_credits": record.completed_credits,
        }
        if record is None:
            record = CreditProgress(student_id=student.id)
            db.add(record)
        record.program_type = data.program_type
        record.completed_credits = data.completed_credits
        record.updated_by = updater.id
        db.flush()
        db.add(build_credit_audit_log(
            updater_id=updater.id,
            record=record,
            student_registration=student.student_id,
            before=before,
            required_credits=required,
        ))
        db.commit()
        db.refresh(record)
        return {"student_id": student.student_id, "credits": credit_payload(record)}
    finally:
        db.close()
