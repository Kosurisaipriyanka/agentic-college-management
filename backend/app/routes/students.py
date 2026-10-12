from fastapi import APIRouter, UploadFile, File
import pandas as pd
import os

from app.database import SessionLocal
from app.models.user import User
from app.models.student import Student

router = APIRouter(
    prefix="/students",
    tags=["Students"]
)

UPLOAD_DIR = "uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)


@router.post("/import")
async def import_students(file: UploadFile = File(...)):

    file_path = os.path.join(UPLOAD_DIR, file.filename)

    with open(file_path, "wb") as buffer:
        buffer.write(await file.read())

    if file.filename.lower().endswith(".csv"):
        df = pd.read_csv(file_path)
    elif file.filename.lower().endswith(".xlsx"):
        df = pd.read_excel(file_path)
    else:
        return {
            "error": "Only CSV and XLSX files are supported"
        }

    required_columns = [
        "student_uni_id",
        "name",
        "department",
        "year"
    ]

    missing_columns = [
        column for column in required_columns
        if column not in df.columns
    ]

    if missing_columns:
        return {
            "error": "Required columns are missing",
            "missing_columns": missing_columns
        }

    db = SessionLocal()

    imported = 0
    skipped = 0
    errors = []

    try:

        for _, row in df.iterrows():

            student_uni_id = str(row["student_uni_id"]).strip()

            existing = db.query(Student).filter(
                Student.student_id == student_uni_id
            ).first()

            if existing:
                skipped += 1
                continue

            user = User(
                user_id=f"STU_{student_uni_id}",
                name=str(row["name"]),
                password_hash="temporary_password",
                role="student"
            )

            db.add(user)
            db.commit()
            db.refresh(user)

            student = Student(
                user_id=user.id,
                student_id=student_uni_id,
                department=str(row["department"]),
                year=int(row["year"])
            )

            db.add(student)
            db.commit()

            imported += 1

        return {
            "message": "Student import completed",
            "total_rows": len(df),
            "imported": imported,
            "skipped": skipped,
            "errors": errors
        }

    finally:
        db.close()