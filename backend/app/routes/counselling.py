from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.database import SessionLocal
from app.models.counselling import CounsellingRecord
from app.models.counsellor import Counsellor
from app.models.student import Student
from app.models.user import User
from app.utils.auth_utils import require_role

router = APIRouter(
    prefix="/counselling",
    tags=["Counselling"]
)


class CounsellingRequest(BaseModel):
    student_id: str = Field(min_length=1, max_length=100)
    parent_name: str = Field(min_length=1, max_length=200)
    reason: str = Field(min_length=1, max_length=500)
    notes: str = Field(default="", max_length=10000)
    follow_up_required: str = "NO"


def normalize_department(department: str) -> str:
    value = (department or "").strip().lower()
    if value in ("iot", "internet of things"):
        return "iot"
    return value


def get_current_counsellor(db, current_user):
    user = db.query(User).filter(
        User.user_id == current_user["user_id"]
    ).first()

    if not user or user.role != "counsellor":
        raise HTTPException(
            status_code=401,
            detail="Counsellor account not found"
        )

    counsellor = db.query(Counsellor).filter(
        Counsellor.user_id == user.id
    ).first()

    if not counsellor:
        raise HTTPException(
            status_code=404,
            detail="Counsellor record not found"
        )

    return counsellor


def get_authorized_student(db, student_id: str, counsellor: Counsellor):
    student = db.query(Student).filter(
        Student.student_id == student_id.strip()
    ).first()

    if not student:
        raise HTTPException(
            status_code=404,
            detail="Student not found"
        )

    if normalize_department(student.department) != normalize_department(
        counsellor.department
    ):
        raise HTTPException(
            status_code=403,
            detail="You can access counselling records only for students in your department"
        )

    return student


@router.post("/record")
def create_counselling_record(
    data: CounsellingRequest,
    current_user=Depends(require_role("counsellor"))
):
    db = SessionLocal()
    try:
        counsellor = get_current_counsellor(db, current_user)
        student = get_authorized_student(db, data.student_id, counsellor)

        parent_name = data.parent_name.strip()
        reason = data.reason.strip()
        follow_up = data.follow_up_required.strip().upper()

        if not parent_name:
            raise HTTPException(status_code=400, detail="Parent name cannot be empty")
        if not reason:
            raise HTTPException(status_code=400, detail="Reason cannot be empty")
        if follow_up not in ("YES", "NO"):
            raise HTTPException(
                status_code=400,
                detail="follow_up_required must be YES or NO"
            )

        record = CounsellingRecord(
            student_id=student.id,
            counsellor_id=counsellor.id,
            parent_name=parent_name,
            meeting_date=datetime.utcnow(),
            reason=reason,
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
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


@router.get("/student/{student_id}")
def get_counselling_history(
    student_id: str,
    current_user=Depends(require_role("counsellor"))
):
    db = SessionLocal()
    try:
        counsellor = get_current_counsellor(db, current_user)
        student = get_authorized_student(db, student_id, counsellor)

        records = db.query(CounsellingRecord).filter(
            CounsellingRecord.student_id == student.id,
            CounsellingRecord.counsellor_id == counsellor.id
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
