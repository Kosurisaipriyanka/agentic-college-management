from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from datetime import datetime

from app.database import SessionLocal
from app.models.student import Student
from app.models.user import User
from app.models.counsellor import Counsellor
from app.models.counselling import CounsellingRecord
from app.models.student_counsellor_assignment import StudentCounsellorAssignment
from app.utils.auth_utils import require_role

router = APIRouter(prefix="/counselling", tags=["Counselling"])


class CounsellingRequest(BaseModel):
    student_id: str = Field(min_length=1, max_length=50)
    parent_name: str = Field(min_length=1, max_length=120)
    reason: str = Field(min_length=1, max_length=500)
    notes: str = Field(default="", max_length=5000)
    follow_up_required: str = "NO"


def get_counsellor_and_assigned_student(db, current_user, student_id):
    user = db.query(User).filter(User.user_id == current_user["user_id"]).first()
    if not user:
        raise HTTPException(status_code=401, detail="Counsellor account not found")
    counsellor = db.query(Counsellor).filter(Counsellor.user_id == user.id).first()
    if not counsellor:
        raise HTTPException(status_code=404, detail="Counsellor profile not found")
    student = db.query(Student).filter(Student.student_id == student_id).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")
    assignment = db.query(StudentCounsellorAssignment).filter(
        StudentCounsellorAssignment.student_id == student.id,
        StudentCounsellorAssignment.counsellor_id == counsellor.id
    ).first()
    if not assignment:
        raise HTTPException(status_code=403, detail="Student is not assigned to this counsellor")
    return counsellor, student


@router.post("/record")
def create_counselling_record(data: CounsellingRequest, current_user=Depends(require_role("counsellor"))):
    db = SessionLocal()
    try:
        counsellor, student = get_counsellor_and_assigned_student(db, current_user, data.student_id)
        follow_up = data.follow_up_required.strip().upper()
        if follow_up not in {"YES", "NO"}:
            raise HTTPException(status_code=400, detail="follow_up_required must be YES or NO")

        record = CounsellingRecord(
            student_id=student.id,
            counsellor_id=counsellor.id,
            parent_name=data.parent_name.strip(),
            meeting_date=datetime.utcnow(),
            reason=data.reason.strip(),
            notes=data.notes.strip(),
            follow_up_required=follow_up
        )
        db.add(record)
        db.commit()
        db.refresh(record)
        return {
            "message": "Counselling record saved successfully",
            "record_id": record.id,
            "student_id": student.student_id,
            "parent_name": record.parent_name,
            "reason": record.reason,
            "follow_up_required": record.follow_up_required
        }
    finally:
        db.close()


@router.get("/student/{student_id}")
def get_counselling_history(student_id: str, current_user=Depends(require_role("counsellor"))):
    db = SessionLocal()
    try:
        counsellor, student = get_counsellor_and_assigned_student(db, current_user, student_id)
        records = db.query(CounsellingRecord).filter(
            CounsellingRecord.student_id == student.id,
            CounsellingRecord.counsellor_id == counsellor.id
        ).order_by(CounsellingRecord.meeting_date.desc()).all()
        return {
            "student_id": student.student_id,
            "total_records": len(records),
            "records": [{
                "record_id": record.id,
                "parent_name": record.parent_name,
                "meeting_date": record.meeting_date,
                "reason": record.reason,
                "notes": record.notes,
                "follow_up_required": record.follow_up_required
            } for record in records]
        }
    finally:
        db.close()
