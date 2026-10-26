from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.database import SessionLocal
from app.models.student import Student
from app.models.subject import Subject
from app.models.marks import Marks
from app.utils.auth_utils import require_role

router = APIRouter(
    prefix="/marks",
    tags=["Marks"]
)


class MarksRequest(BaseModel):
    student_id: str = Field(min_length=1, max_length=100)
    coursecode: str = Field(min_length=1, max_length=100)
    exam_type: str = Field(min_length=1, max_length=100)
    marks_obtained: float = Field(ge=0, allow_inf_nan=False)
    max_marks: float = Field(gt=0, allow_inf_nan=False)


@router.post("/add")
def add_marks(
    data: MarksRequest,
    current_user=Depends(require_role("hod"))
):
    if data.marks_obtained > data.max_marks:
        raise HTTPException(
            status_code=400,
            detail="Marks obtained cannot exceed maximum marks"
        )

    db = SessionLocal()
    try:
        student = db.query(Student).filter(
            Student.student_id == data.student_id.strip()
        ).first()
        if not student:
            raise HTTPException(status_code=404, detail="Student not found")

        subject = db.query(Subject).filter(
            Subject.code == data.coursecode.strip()
        ).first()
        if not subject:
            raise HTTPException(status_code=404, detail="Subject not found")

        percentage = (data.marks_obtained / data.max_marks) * 100
        if percentage >= 90:
            grade = "A+"
        elif percentage >= 80:
            grade = "A"
        elif percentage >= 70:
            grade = "B"
        elif percentage >= 60:
            grade = "C"
        elif percentage >= 50:
            grade = "D"
        else:
            grade = "F"

        status = "PASS" if percentage >= 40 else "FAIL"
        record = Marks(
            student_id=student.id,
            subject_id=subject.id,
            exam_type=data.exam_type.strip(),
            marks_obtained=data.marks_obtained,
            max_marks=data.max_marks,
            grade=grade,
            status=status
        )
        db.add(record)
        db.commit()
        db.refresh(record)
        return {
            "message": "Marks added successfully",
            "record_id": record.id,
            "student_id": student.student_id,
            "subject": subject.code,
            "exam_type": data.exam_type.strip(),
            "marks": data.marks_obtained,
            "max_marks": data.max_marks,
            "percentage": round(percentage, 2),
            "grade": grade,
            "status": status
        }
    finally:
        db.close()


@router.get("/student/{student_id}")
def get_student_marks(
    student_id: str,
    current_user=Depends(require_role("hod"))
):
    db = SessionLocal()
    try:
        student = db.query(Student).filter(
            Student.student_id == student_id
        ).first()
        if not student:
            raise HTTPException(status_code=404, detail="Student not found")

        records = db.query(Marks, Subject).join(
            Subject,
            Marks.subject_id == Subject.id
        ).filter(Marks.student_id == student.id).all()
        return {
            "student_id": student.student_id,
            "total_records": len(records),
            "marks": [
                {
                    "subject_code": subject.code,
                    "subject_name": subject.name,
                    "exam_type": mark.exam_type,
                    "marks_obtained": mark.marks_obtained,
                    "max_marks": mark.max_marks,
                    "grade": mark.grade,
                    "status": mark.status
                }
                for mark, subject in records
            ]
        }
    finally:
        db.close()


@router.get("/backlogs/{student_id}")
def get_student_backlogs(
    student_id: str,
    current_user=Depends(require_role("hod"))
):
    db = SessionLocal()
    try:
        student = db.query(Student).filter(
            Student.student_id == student_id
        ).first()
        if not student:
            raise HTTPException(status_code=404, detail="Student not found")

        records = db.query(Marks, Subject).join(
            Subject,
            Marks.subject_id == Subject.id
        ).filter(
            Marks.student_id == student.id,
            Marks.status == "FAIL"
        ).all()
        return {
            "student_id": student.student_id,
            "total_backlogs": len(records),
            "backlogs": [
                {
                    "subject_code": subject.code,
                    "subject_name": subject.name,
                    "exam_type": mark.exam_type,
                    "marks_obtained": mark.marks_obtained,
                    "max_marks": mark.max_marks,
                    "status": mark.status
                }
                for mark, subject in records
            ]
        }
    finally:
        db.close()
