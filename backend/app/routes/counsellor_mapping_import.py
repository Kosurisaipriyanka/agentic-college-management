import hashlib
import hmac
import json
import secrets
from datetime import datetime, timedelta, timezone
from io import BytesIO
from pathlib import Path

import pandas as pd
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from jose import JWTError, jwt
from passlib.context import CryptContext
from sqlalchemy.exc import IntegrityError

from app.database import SessionLocal
from app.models.counsellor import Counsellor
from app.models.consumed_mapping_import_token import ConsumedMappingImportToken
from app.models.student import Student
from app.models.student_counsellor_assignment import StudentCounsellorAssignment
from app.models.user import User
from app.utils.auth_utils import ALGORITHM, SECRET_KEY, require_role

router = APIRouter(prefix="/hod", tags=["HOD Imports"])
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
MAX_IMPORT_BYTES = 10 * 1024 * 1024
PREVIEW_TOKEN_LIFETIME = timedelta(minutes=15)
COUNSELLOR_DEPARTMENT = "Internet of Things"


class _ConfirmationTokenAlreadyUsed(Exception):
    pass


def _normalize(value):
    if pd.isna(value):
        return ""
    result = str(value).strip()
    return result[:-2] if result.endswith(".0") else result


async def _read_mapping_file(file: UploadFile):
    filename = Path(file.filename or "").name
    try:
        if Path(filename).suffix.lower() != ".xlsx":
            raise HTTPException(
                status_code=400,
                detail="Upload the master Excel workbook (.xlsx)",
            )
        raw = await file.read(MAX_IMPORT_BYTES + 1)
        if not raw:
            raise HTTPException(status_code=400, detail="File is empty")
        if len(raw) > MAX_IMPORT_BYTES:
            raise HTTPException(
                status_code=413,
                detail="Workbook must be 10 MiB or smaller",
            )

        try:
            sheets = pd.read_excel(BytesIO(raw), sheet_name=None, dtype=str)
        except Exception as exc:
            raise HTTPException(
                status_code=400,
                detail="Could not read Excel workbook",
            ) from exc

        mapping_sheet = next(
            (
                name
                for name in sheets
                if name.strip().lower() == "student_counsellor_map"
            ),
            None,
        )
        if mapping_sheet is None:
            raise HTTPException(
                status_code=400,
                detail="Workbook must contain the Student_Counsellor_Map sheet",
            )

        df = sheets[mapping_sheet]
        df.columns = [str(column).strip().lower() for column in df.columns]
        required = {"student_id", "counsellor_name", "counsellor_employee_id"}
        missing = sorted(required - set(df.columns))
        if missing:
            raise HTTPException(
                status_code=400,
                detail={
                    "message": "Mapping sheet is missing required columns",
                    "missing_columns": missing,
                },
            )
        return filename, raw, df
    finally:
        await file.close()


def _current_assignment(db, student_id):
    return (
        db.query(StudentCounsellorAssignment)
        .filter(StudentCounsellorAssignment.student_id == student_id)
        .first()
    )


def _counsellor_summary(db, counsellor_id):
    profile = db.query(Counsellor).filter(Counsellor.id == counsellor_id).first()
    if not profile:
        return None
    user = db.query(User).filter(User.id == profile.user_id).first()
    if not user:
        return None
    return {"user_id": user.user_id, "name": user.name}


def _build_import_plan(db, filename, df):
    plan = {
        "filename": filename,
        "mapping_rows": len(df),
        "account_changes": [],
        "new_assignments": [],
        "updated_assignments": [],
        "unchanged_assignments": [],
        "removed_assignments": [],
        "unresolved": [],
        "errors": [],
    }
    seen_students = set()
    planned_account_ids = set()
    planned_account_names = {}

    for index, row in df.iterrows():
        row_number = index + 2
        student_id = _normalize(row.get("student_id"))
        counsellor_name = _normalize(row.get("counsellor_name"))
        employee_id = _normalize(row.get("counsellor_employee_id"))

        if not student_id or not counsellor_name:
            plan["errors"].append(
                f"Row {row_number}: missing student ID or counsellor name"
            )
            continue
        if student_id in seen_students:
            plan["errors"].append(
                f"Row {row_number}: duplicate student mapping for {student_id}"
            )
            continue
        seen_students.add(student_id)

        student = db.query(Student).filter(Student.student_id == student_id).first()
        if not student:
            plan["unresolved"].append(
                {
                    "student_id": student_id,
                    "counsellor": counsellor_name,
                    "reason": "Student not found in database",
                    "assignment_preserved": True,
                }
            )
            continue

        existing_assignment = _current_assignment(db, student.id)
        current_counsellor = (
            _counsellor_summary(db, existing_assignment.counsellor_id)
            if existing_assignment
            else None
        )

        if not employee_id:
            plan["unresolved"].append(
                {
                    "student_id": student_id,
                    "counsellor": counsellor_name,
                    "reason": "No employee ID supplied; student remains under HOD oversight only",
                    "assignment_preserved": not bool(existing_assignment),
                }
            )
            if existing_assignment:
                plan["removed_assignments"].append(
                    {
                        "student_id": student_id,
                        "current_counsellor": current_counsellor,
                        "reason": "Blank employee ID; removal requires confirmation",
                    }
                )
            continue

        if not employee_id.isdigit() or len(employee_id) != 4:
            plan["unresolved"].append(
                {
                    "student_id": student_id,
                    "counsellor": counsellor_name,
                    "reason": "Employee ID is not a verified 4-digit ID",
                    "assignment_preserved": True,
                }
            )
            continue

        user = db.query(User).filter(User.user_id == employee_id).first()
        is_matching_hod_counsellor = bool(
            user
            and user.role == "hod"
            and (user.name or "").strip().casefold()
            == counsellor_name.strip().casefold()
        )
        if user and user.role != "counsellor" and not is_matching_hod_counsellor:
            plan["unresolved"].append(
                {
                    "student_id": student_id,
                    "counsellor": counsellor_name,
                    "reason": (
                        f"Employee ID {employee_id} already belongs to role "
                        f"{user.role}; no account or assignment was changed"
                    ),
                    "assignment_preserved": True,
                }
            )
            continue

        profile = (
            db.query(Counsellor)
            .filter(Counsellor.user_id == user.id)
            .first()
            if user
            else None
        )
        if employee_id not in planned_account_ids:
            if not user:
                plan["account_changes"].append(
                    {
                        "action": "create_account",
                        "user_id": employee_id,
                        "name": counsellor_name,
                    }
                )
                planned_account_ids.add(employee_id)
                planned_account_names[employee_id] = counsellor_name
            elif not profile:
                plan["account_changes"].append(
                    {
                        "action": "create_profile",
                        "user_id": employee_id,
                        "name": user.name,
                    }
                )
                planned_account_ids.add(employee_id)
            elif profile.department != COUNSELLOR_DEPARTMENT:
                plan["account_changes"].append(
                    {
                        "action": "update_department",
                        "user_id": employee_id,
                        "name": user.name,
                        "from": profile.department,
                        "to": COUNSELLOR_DEPARTMENT,
                    }
                )
                planned_account_ids.add(employee_id)

        assignment_plan = {
            "student_id": student_id,
            "employee_id": employee_id,
            "counsellor": {
                "user_id": employee_id,
                "name": (
                    user.name
                    if user
                    else planned_account_names.get(employee_id, counsellor_name)
                ),
            },
            "current_counsellor": current_counsellor,
        }
        if not existing_assignment:
            plan["new_assignments"].append(assignment_plan)
        elif not profile or existing_assignment.counsellor_id != profile.id:
            plan["updated_assignments"].append(assignment_plan)
        else:
            plan["unchanged_assignments"].append(assignment_plan)

    return plan


def _plan_fingerprint(plan):
    canonical = json.dumps(plan, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _preview_token(raw, plan, hod_user_id):
    expires_at = datetime.now(timezone.utc) + PREVIEW_TOKEN_LIFETIME
    token = jwt.encode(
        {
            "purpose": "counsellor_mapping_import",
            "jti": secrets.token_urlsafe(32),
            "hod_user_id": hod_user_id,
            "plan_hash": _plan_fingerprint(plan),
            "file_hash": hashlib.sha256(raw).hexdigest(),
            "exp": expires_at,
        },
        SECRET_KEY,
        algorithm=ALGORITHM,
    )
    return token, expires_at


@router.post("/import-counsellor-mapping/preview")
async def preview_counsellor_mapping(
    file: UploadFile = File(...),
    current_user=Depends(require_role("hod")),
):
    """Preview proposed counsellor account and assignment changes without writing."""
    filename, raw, df = await _read_mapping_file(file)
    db = SessionLocal()
    try:
        plan = _build_import_plan(db, filename, df)
    finally:
        db.close()

    token, expires_at = _preview_token(
        raw,
        plan,
        current_user["user_id"],
    )
    return {
        "plan": plan,
        "confirmation_token": token,
        "expires_at": expires_at.isoformat(),
    }


def _decode_confirmation_token(token, current_user):
    try:
        claims = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    except JWTError as exc:
        raise HTTPException(
            status_code=400,
            detail="Confirmation token is invalid or expired; preview the workbook again",
        ) from exc
    if claims.get("purpose") != "counsellor_mapping_import":
        raise HTTPException(status_code=400, detail="Invalid confirmation token")
    if not isinstance(claims.get("jti"), str):
        raise HTTPException(status_code=400, detail="Invalid confirmation token")
    if claims.get("hod_user_id") != current_user["user_id"]:
        raise HTTPException(
            status_code=403,
            detail="Confirmation token belongs to a different HOD",
        )
    return claims


def _apply_import_plan(db, plan):
    created_accounts = []
    for account_change in plan["account_changes"]:
        employee_id = account_change["user_id"]
        if account_change["action"] == "create_account":
            temporary_password = "Tmp-" + secrets.token_urlsafe(18) + "9a"
            user = User(
                user_id=employee_id,
                name=account_change["name"],
                password_hash=pwd_context.hash(temporary_password),
                role="counsellor",
                must_change_password=True,
            )
            db.add(user)
            db.flush()
            profile = Counsellor(
                user_id=user.id,
                department=COUNSELLOR_DEPARTMENT,
            )
            db.add(profile)
            db.flush()
            created_accounts.append(
                {
                    "user_id": employee_id,
                    "name": account_change["name"],
                    "temporary_password": temporary_password,
                }
            )
        elif account_change["action"] == "create_profile":
            user = db.query(User).filter(User.user_id == employee_id).first()
            if not user:
                raise RuntimeError("Planned counsellor account no longer exists")
            profile = Counsellor(
                user_id=user.id,
                department=COUNSELLOR_DEPARTMENT,
            )
            db.add(profile)
            db.flush()
        elif account_change["action"] == "update_department":
            user = db.query(User).filter(User.user_id == employee_id).first()
            profile = (
                db.query(Counsellor)
                .filter(Counsellor.user_id == user.id)
                .first()
                if user
                else None
            )
            if not profile:
                raise RuntimeError("Planned counsellor profile no longer exists")
            profile.department = COUNSELLOR_DEPARTMENT
        else:
            raise RuntimeError("Unknown planned account change")

    for category, action in (
        ("new_assignments", "create"),
        ("updated_assignments", "update"),
        ("unchanged_assignments", "unchanged"),
        ("removed_assignments", "remove"),
    ):
        for item in plan[category]:
            student = db.query(Student).filter(
                Student.student_id == item["student_id"]
            ).first()
            if not student:
                raise RuntimeError("Planned student no longer exists")
            assignment = _current_assignment(db, student.id)

            if action == "remove":
                if not assignment:
                    raise RuntimeError("Planned assignment no longer exists")
                db.delete(assignment)
                continue

            user = db.query(User).filter(User.user_id == item["employee_id"]).first()
            profile = (
                db.query(Counsellor)
                .filter(Counsellor.user_id == user.id)
                .first()
                if user
                else None
            )
            if not profile:
                raise RuntimeError("Planned counsellor profile no longer exists")

            if action == "create":
                if assignment:
                    raise RuntimeError("Student already has an assignment")
                db.add(
                    StudentCounsellorAssignment(
                        student_id=student.id,
                        counsellor_id=profile.id,
                    )
                )
            elif action == "update":
                if not assignment or assignment.counsellor_id == profile.id:
                    raise RuntimeError("Planned assignment has changed")
                assignment.counsellor_id = profile.id
            elif (
                not assignment
                or assignment.counsellor_id != profile.id
            ):
                raise RuntimeError("Planned assignment has changed")

    db.flush()
    return created_accounts


@router.post("/import-counsellor-mapping")
async def import_counsellor_mapping(
    file: UploadFile = File(...),
    confirmation_token: str = Form(...),
    current_user=Depends(require_role("hod")),
):
    """Apply a previously previewed counsellor mapping after explicit confirmation."""
    try:
        claims = _decode_confirmation_token(confirmation_token, current_user)
    except HTTPException:
        await file.close()
        raise
    filename, raw, df = await _read_mapping_file(file)
    if not hmac.compare_digest(
        claims.get("file_hash", ""),
        hashlib.sha256(raw).hexdigest(),
    ):
        raise HTTPException(
            status_code=409,
            detail="Workbook differs from the preview; preview it again",
        )

    db = SessionLocal()
    try:
        with db.begin():
            db.add(
                ConsumedMappingImportToken(
                    token_id=claims["jti"],
                    hod_user_id=current_user["user_id"],
                    plan_hash=claims["plan_hash"],
                )
            )
            try:
                db.flush()
            except IntegrityError as exc:
                raise _ConfirmationTokenAlreadyUsed from exc

            plan = _build_import_plan(db, filename, df)
            if not hmac.compare_digest(
                claims.get("plan_hash", ""),
                _plan_fingerprint(plan),
            ):
                raise HTTPException(
                    status_code=409,
                    detail="Import plan has changed; preview the workbook again",
                )
            created_accounts = _apply_import_plan(db, plan)
        return {
            "filename": filename,
            "mapping_rows": plan["mapping_rows"],
            "created_counsellor_accounts": len(created_accounts),
            "created_assignments": len(plan["new_assignments"]),
            "updated_assignments": len(plan["updated_assignments"]),
            "removed_assignments": len(plan["removed_assignments"]),
            "unresolved_count": len(plan["unresolved"]),
            "unresolved": plan["unresolved"],
            "errors": plan["errors"],
            "new_account_credentials": created_accounts,
        }
    except _ConfirmationTokenAlreadyUsed as exc:
        raise HTTPException(
            status_code=409,
            detail="Confirmation token has already been used",
        ) from exc
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail="Counsellor mapping import failed; no changes were committed",
        ) from exc
    finally:
        db.close()
