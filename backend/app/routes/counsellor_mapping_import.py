import secrets
from io import BytesIO
from pathlib import Path

import pandas as pd
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from passlib.context import CryptContext

from app.database import SessionLocal
from app.models.counsellor import Counsellor
from app.models.student import Student
from app.models.student_counsellor_assignment import StudentCounsellorAssignment
from app.models.user import User
from app.utils.auth_utils import require_role

router = APIRouter(prefix="/hod", tags=["HOD Imports"])
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
MAX_IMPORT_BYTES = 10 * 1024 * 1024


def _normalize(value):
    if pd.isna(value):
        return ""
    result = str(value).strip()
    return result[:-2] if result.endswith(".0") else result


@router.post("/import-counsellor-mapping")
async def import_counsellor_mapping(
    file: UploadFile = File(...),
    current_user=Depends(require_role("hod")),
):
    """Import verified Student_Counsellor_Map assignments from the master XLSX workbook."""
    filename = Path(file.filename or "").name
    if Path(filename).suffix.lower() != ".xlsx":
        raise HTTPException(status_code=400, detail="Upload the master Excel workbook (.xlsx)")
    raw = await file.read(MAX_IMPORT_BYTES + 1)
    if not raw:
        raise HTTPException(status_code=400, detail="File is empty")
    if len(raw) > MAX_IMPORT_BYTES:
        raise HTTPException(status_code=413, detail="Workbook must be 10 MiB or smaller")

    try:
        sheets = pd.read_excel(BytesIO(raw), sheet_name=None, dtype=str)
    except Exception:
        raise HTTPException(status_code=400, detail="Could not read Excel workbook")

    mapping_sheet = next((name for name in sheets if name.strip().lower() == "student_counsellor_map"), None)
    if mapping_sheet is None:
        raise HTTPException(status_code=400, detail="Workbook must contain the Student_Counsellor_Map sheet")

    df = sheets[mapping_sheet]
    df.columns = [str(column).strip().lower() for column in df.columns]
    required = {"student_id", "counsellor_name", "counsellor_employee_id"}
    missing = sorted(required - set(df.columns))
    if missing:
        raise HTTPException(status_code=400, detail={"message": "Mapping sheet is missing required columns", "missing_columns": missing})

    db = SessionLocal()
    created_accounts = []
    updated_assignments = 0
    created_assignments = 0
    unresolved = []
    errors = []
    seen_students = set()
    try:
        for index, row in df.iterrows():
            row_number = index + 2
            student_id = _normalize(row.get("student_id"))
            counsellor_name = _normalize(row.get("counsellor_name"))
            employee_id = _normalize(row.get("counsellor_employee_id"))

            if not student_id or not counsellor_name:
                errors.append(f"Row {row_number}: missing student ID or counsellor name")
                continue
            if student_id in seen_students:
                errors.append(f"Row {row_number}: duplicate student mapping for {student_id}")
                continue
            seen_students.add(student_id)

            student = db.query(Student).filter(Student.student_id == student_id).first()
            if not student:
                unresolved.append({"student_id": student_id, "counsellor": counsellor_name, "reason": "Student not found in database"})
                continue

            # HTE rows without a verified employee ID intentionally remain HOD-only.
            if not employee_id:
                unresolved.append({"student_id": student_id, "counsellor": counsellor_name, "reason": "No employee ID supplied; student remains under HOD oversight only"})
                continue
            if not employee_id.isdigit() or len(employee_id) != 4:
                unresolved.append({"student_id": student_id, "counsellor": counsellor_name, "reason": "Employee ID is not a verified 4-digit ID"})
                continue

            user = db.query(User).filter(User.user_id == employee_id).first()
            # A user may hold HOD and counsellor access only when the existing HOD
            # account's name matches the verified mapping. Never change its role/password.
            is_matching_hod_counsellor = bool(
                user
                and user.role == "hod"
                and (user.name or "").strip().casefold() == counsellor_name.strip().casefold()
            )
            if user and user.role != "counsellor" and not is_matching_hod_counsellor:
                unresolved.append({"student_id": student_id, "counsellor": counsellor_name, "reason": f"Employee ID {employee_id} already belongs to role {user.role}; no account was changed"})
                continue

            if not user:
                temporary_password = "Tmp-" + secrets.token_urlsafe(18) + "9a"
                user = User(
                    user_id=employee_id,
                    name=counsellor_name,
                    password_hash=pwd_context.hash(temporary_password),
                    role="counsellor",
                    must_change_password=True,
                )
                db.add(user)
                db.flush()
                profile = Counsellor(user_id=user.id, department="Internet of Things")
                db.add(profile)
                db.flush()
                created_accounts.append({
                    "user_id": employee_id,
                    "name": counsellor_name,
                    "temporary_password": temporary_password,
                })
            else:
                profile = db.query(Counsellor).filter(Counsellor.user_id == user.id).first()
                if not profile:
                    profile = Counsellor(user_id=user.id, department="Internet of Things")
                    db.add(profile)
                    db.flush()
                else:
                    profile.department = "Internet of Things"

            profile = db.query(Counsellor).filter(Counsellor.user_id == user.id).first()
            existing = db.query(StudentCounsellorAssignment).filter(
                StudentCounsellorAssignment.student_id == student.id
            ).first()
            if existing:
                if existing.counsellor_id != profile.id:
                    existing.counsellor_id = profile.id
                    updated_assignments += 1
            else:
                db.add(StudentCounsellorAssignment(student_id=student.id, counsellor_id=profile.id))
                created_assignments += 1

        db.commit()
        return {
            "filename": filename,
            "mapping_rows": len(df),
            "created_counsellor_accounts": len(created_accounts),
            "created_assignments": created_assignments,
            "updated_assignments": updated_assignments,
            "unresolved_count": len(unresolved),
            "unresolved": unresolved,
            "errors": errors,
            "new_account_credentials": created_accounts,
            "security_note": "Existing HOD accounts retain their role and password. HTE rows without a verified employee ID remain under HOD oversight only. Newly created counsellors must change their temporary password at first login.",
        }
    except HTTPException:
        db.rollback()
        raise
    except Exception:
        db.rollback()
        raise HTTPException(status_code=500, detail="Counsellor mapping import failed; no changes were committed")
    finally:
        await file.close()
        db.close()
