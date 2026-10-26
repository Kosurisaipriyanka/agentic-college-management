from io import BytesIO
from pathlib import Path

import pandas as pd
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from passlib.context import CryptContext
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from app.database import SessionLocal
from app.models.user import User
from app.models.student import Student
from app.utils.auth_utils import require_role

router = APIRouter(prefix="/students", tags=["Students"])
password_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
MAX_UPLOAD_BYTES = 10 * 1024 * 1024
ALLOWED_EXTENSIONS = {".csv", ".xlsx"}


@router.post("/import")
async def import_students(
    file: UploadFile = File(...),
    current_user=Depends(require_role("hod")),
):
    """Import student records from a HOD-uploaded CSV/XLSX file.

    New accounts are created with a temporary password and must change it
    immediately after their first login. Upload data is parsed in memory; the
    client-provided filename is never used as a filesystem path.
    """
    extension = Path(file.filename or "").suffix.lower()
    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail="Only CSV and XLSX files are supported",
        )

    content = await file.read(MAX_UPLOAD_BYTES + 1)
    await file.close()
    if not content:
        raise HTTPException(status_code=400, detail="The uploaded file is empty")
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=413,
            detail="The upload must be 10 MB or smaller",
        )

    try:
        if extension == ".csv":
            df = pd.read_csv(BytesIO(content))
        else:
            df = pd.read_excel(BytesIO(content))
    except Exception:
        raise HTTPException(
            status_code=400,
            detail="Could not read the uploaded file. Check that it is a valid CSV or XLSX.",
        )

    df.columns = [str(column).strip().lower() for column in df.columns]
    required_columns = ["student_uni_id", "name", "department", "year"]
    missing_columns = [column for column in required_columns if column not in df.columns]
    if missing_columns:
        raise HTTPException(
            status_code=400,
            detail={
                "message": "Required columns are missing",
                "missing_columns": missing_columns,
            },
        )
    if df.empty:
        raise HTTPException(status_code=400, detail="The file contains no student rows")

    db = SessionLocal()
    imported = 0
    skipped = 0
    errors = []
    try:
        for index, row in df.iterrows():
            row_number = index + 2
            try:
                raw_student_id = row["student_uni_id"]
                if pd.isna(raw_student_id) or not str(raw_student_id).strip():
                    raise ValueError("Student ID is required")
                student_id = str(raw_student_id).strip()
                if student_id.endswith(".0"):
                    student_id = student_id[:-2]

                name = "" if pd.isna(row["name"]) else str(row["name"]).strip()
                department = (
                    "" if pd.isna(row["department"])
                    else str(row["department"]).strip()
                )
                raw_year = row["year"]
                if not name:
                    raise ValueError("Student name is required")
                if not department:
                    raise ValueError("Department is required")
                if pd.isna(raw_year):
                    raise ValueError("Year is required")
                year_number = float(raw_year)
                if not year_number.is_integer() or int(year_number) not in range(1, 5):
                    raise ValueError("Year must be a whole number from 1 to 4")
                year = int(year_number)

                if db.query(Student).filter(Student.student_id == student_id).first():
                    skipped += 1
                    errors.append(f"Row {row_number}: Student ID already exists")
                    continue

                user_id = f"STU_{student_id}"
                if db.query(User).filter(User.user_id == user_id).first():
                    skipped += 1
                    errors.append(f"Row {row_number}: User account already exists")
                    continue

                user = User(
                    user_id=user_id,
                    name=name,
                    password_hash=password_context.hash(f"{user_id}_password"),
                    role="student",
                    must_change_password=True,
                )
                db.add(user)
                db.flush()

                student = Student(
                    user_id=user.id,
                    student_id=student_id,
                    department=department,
                    year=year,
                )
                db.add(student)
                db.commit()
                imported += 1
            except (ValueError, TypeError) as row_error:
                db.rollback()
                skipped += 1
                errors.append(f"Row {row_number}: {row_error}")
            except IntegrityError:
                db.rollback()
                skipped += 1
                errors.append(f"Row {row_number}: Duplicate or invalid student data")
            except SQLAlchemyError:
                db.rollback()
                skipped += 1
                errors.append(f"Row {row_number}: Database error while importing this student")

        return {
            "message": "Student import completed",
            "total_rows": len(df),
            "imported": imported,
            "skipped": skipped,
            "errors": errors,
        }
    finally:
        db.close()
