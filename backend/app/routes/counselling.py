from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from datetime import datetime

from app.database import SessionLocal
from app.models.student import Student
from app.models.user import User
from app.models.counsellor import Counsellor
from app.models.counselling import CounsellingRecord
from app.utils.auth_utils import require_role

router = APIRouter(
    prefix="/counselling",
    tags=["Counselling"]
)


class CounsellingRequest(BaseModel):
    student_id: str
    parent_name: str
    reason: str
    notes: str
    follow_up_required: str = "NO"


@router.post("/record")
def create_counselling_record(
    data: CounsellingRequest,
    current_user=Depends(require_role("counsellor"))
):

    db = SessionLocal()

    try:
        user = db.query(User).filter(
            User.user_id == current_user["user_id"]
        ).first()

        counsellor = db.query(Counsellor).filter(
            Counsellor.user_id == user.id
        ).first()

        if not counsellor:
            raise HTTPException(
                status_code=404,
                detail="Counsellor record not found"
            )

        student = db.query(Student).filter(
            Student.student_id == data.student_id
        ).first()

        if not student:
            raise HTTPException(
                status_code=404,
                detail="Student not found"
            )

        record = CounsellingRecord(
            student_id=student.id,
            counsellor_id=counsellor.id,
            parent_name=data.parent_name,
            meeting_date=datetime.utcnow(),
            reason=data.reason,
            notes=data.notes,
            follow_up_required=data.follow_up_required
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
def get_counselling_history(
    student_id: str,
    current_user=Depends(require_role("counsellor"))
):

    db = SessionLocal()

    try:
        student = db.query(Student).filter(
            Student.student_id == student_id
        ).first()

        if not student:
            raise HTTPException(
                status_code=404,
                detail="Student not found"
            )

        records = db.query(CounsellingRecord).filter(
            CounsellingRecord.student_id == student.id
        ).order_by(
            CounsellingRecord.meeting_date.desc()
        ).all()

        return {
            "student_id": student.student_id,
            "total_records": len(records),
            "records": [
                {
                    "record_id": record.id,
                    "parent_name": record.parent_name,
                    "meeting_date": record.meeting_date,
                    "reason": record.reason,
                    "notes": record.notes,
                    "follow_up_required": record.follow_up_required
                }
                for record in records
            ]
        }

    finally:
        db.close()