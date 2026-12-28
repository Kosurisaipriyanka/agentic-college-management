import os
import secrets
from pathlib import Path

import pandas as pd
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from passlib.context import CryptContext

from app.database import SessionLocal
from app.models.department import Department
from app.models.student import Student
from app.models.subject import Subject
from app.models.user import User
from app.utils.auth_utils import require_role

router = APIRouter(prefix="/hod", tags=["HOD Imports"])
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
MAX_IMPORT_BYTES = 10 * 1024 * 1024


async def read_spreadsheet(file: UploadFile):
    filename = Path(file.filename or "").name
    extension = Path(filename).suffix.lower()
    if extension not in {".csv", ".xlsx"}:
        raise HTTPException(status_code=400, detail="Only CSV and XLSX files are supported")
    data = await file.read(MAX_IMPORT_BYTES + 1)
    if not data:
        raise HTTPException(status_code=400, detail="File is empty")
    if len(data) > MAX_IMPORT_BYTES:
        raise HTTPException(status_code=413, detail="File must be 10 MiB or smaller")
    try:
        from io import BytesIO
        if extension == ".csv":
            df = pd.read_csv(BytesIO(data), dtype=str)
        else:
            df = pd.read_excel(BytesIO(data), dtype=str)
    except Exception:
        raise HTTPException(status_code=400, detail="Could not read spreadsheet")
    df.columns = [str(column).strip().lower() for column in df.columns]
    return filename, df


def validate_roster_dataframe(df, required_columns, label):
    missing = sorted(set(required_columns) - set(df.columns))
    if missing:
        raise ValueError("Missing required columns: " + ", ".join(missing))
    non_blank_rows = df.replace(r"^\\s*$", pd.NA, regex=True).dropna(how="all")
    if non_blank_rows.empty:
        raise ValueError(f"{label} worksheet contains no data rows")


def normalize_id(value):
    if pd.isna(value):
        return ""
    result = str(value).strip()
    return result[:-2] if result.endswith(".0") else result


@router.post("/import-students")
async def import_student_roster(file: UploadFile = File(...), current_user=Depends(require_role("hod"))):
    filename, df = await read_spreadsheet(file)
    try:
        validate_roster_dataframe(df, {"student_uni_id", "name", "year"}, "Student roster")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    db = SessionLocal()
    created, skipped, errors = 0, 0, []
    seen = set()
    try:
        department = db.query(Department).filter(
            (Department.code.ilike("iot")) | (Department.name.ilike("internet of things"))
        ).first()
        if not department:
            department = Department(name="Internet of Things", code="IoT")
            db.add(department)
            db.flush()
        for index, row in df.iterrows():
            row_number = index + 2
            registration = normalize_id(row.get("student_uni_id"))
            name = str(row.get("name") or "").strip()
            year_text = normalize_id(row.get("year"))
            try:
                if not registration:
                    raise ValueError("Student registration number is missing")
                if registration in seen:
                    raise ValueError("Duplicate registration number in this file")
                seen.add(registration)
                if not name or name.lower() == "nan":
                    raise ValueError("Student name is missing")
                try:
                    year = int(year_text)
                except (TypeError, ValueError):
                    raise ValueError("Year must be a whole number from 1 to 4")
                if year not in {1, 2, 3, 4}:
                    raise ValueError("Year must be between 1 and 4")
                existing = db.query(Student).filter(Student.student_id == registration).first()
                if existing:
                    skipped += 1
                    errors.append(f"Row {row_number}: Student already exists: {registration}")
                    continue
                pending_id = "PENDING_" + registration
                if db.query(User).filter(User.user_id == pending_id).first():
                    raise ValueError("A pending account ID already exists; review this record manually")
                user = User(
                    user_id=pending_id,
                    name=name,
                    password_hash=pwd_context.hash(secrets.token_urlsafe(32)),
                    role="student"
                )
                db.add(user)
                db.flush()
                db.add(Student(user_id=user.id, student_id=registration, department="Internet of Things", year=year))
                created += 1
            except ValueError as exc:
                skipped += 1
                errors.append(f"Row {row_number}: {exc}")
        db.commit()
        return {"filename": filename, "total_rows": len(df), "created": created, "updated": 0, "skipped": skipped, "errors": errors,
                "note": "Imported students have no usable shared password. Use HOD account provisioning to set each student's password."}
    except HTTPException:
        db.rollback()
        raise
    except Exception:
        db.rollback()
        raise HTTPException(status_code=500, detail="Student roster import failed")
    finally:
        await file.close()
        db.close()


@router.post("/import-subjects")
async def import_subject_roster(file: UploadFile = File(...), current_user=Depends(require_role("hod"))):
    filename, df = await read_spreadsheet(file)
    try:
        validate_roster_dataframe(df, {"coursecode", "course_name", "year"}, "Subject roster")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    db = SessionLocal()
    created, updated, skipped, errors = 0, 0, 0, []
    seen = set()
    try:
        department = db.query(Department).filter(
            (Department.code.ilike("iot")) | (Department.name.ilike("internet of things"))
        ).first()
        if not department:
            department = Department(name="Internet of Things", code="IoT")
            db.add(department)
            db.flush()
        for index, row in df.iterrows():
            row_number = index + 2
            code = normalize_id(row.get("coursecode"))
            name = str(row.get("course_name") or "").strip()
            year_text = normalize_id(row.get("year"))
            try:
                if not code or code.lower() == "nan":
                    raise ValueError("Course code is missing")
                if code in seen:
                    raise ValueError("Duplicate course code in this file")
                seen.add(code)
                if not name or name.lower() == "nan":
                    raise ValueError("Verified course name is missing")
                try:
                    year = int(year_text)
                except (TypeError, ValueError):
                    raise ValueError("Year must be a whole number from 1 to 4")
                if year not in {1, 2, 3, 4}:
                    raise ValueError("Year must be between 1 and 4")
                subject = db.query(Subject).filter(Subject.code == code).first()
                if subject:
                    subject.name = name
                    subject.year = year
                    subject.department_id = department.id
                    updated += 1
                else:
                    db.add(Subject(name=name, code=code, year=year, department_id=department.id))
                    created += 1
            except ValueError as exc:
                skipped += 1
                errors.append(f"Row {row_number}: {exc}")
        db.commit()
        return {"filename": filename, "total_rows": len(df), "created": created, "updated": updated, "skipped": skipped, "errors": errors}
    except HTTPException:
        db.rollback()
        raise
    except Exception:
        db.rollback()
        raise HTTPException(status_code=500, detail="Subject roster import failed")
    finally:
        await file.close()
        db.close()
