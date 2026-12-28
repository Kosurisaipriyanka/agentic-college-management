import math
from io import BytesIO
from pathlib import Path

import pandas as pd
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile

from app.database import SessionLocal
from app.models.attendance import Attendance
from app.models.counsellor import Counsellor
from app.models.department import Department
from app.models.parent import Parent
from app.models.student import Student
from app.models.student_counsellor_assignment import StudentCounsellorAssignment
from app.models.subject import Subject
from app.models.user import User
from app.utils.auth_utils import require_role

router = APIRouter(prefix="/hod/master-import", tags=["Master Workbook Import"])
MAX_IMPORT_BYTES = 10 * 1024 * 1024

EXPECTED_COLUMNS = {
    "students": {"student_id", "full_name", "department", "year"},
    "parents": {"parent_id", "parent_name", "student_id", "relationship", "login_username"},
    "staff": {"staff_id", "name", "department", "designation", "role", "login_username"},
    "student_counsellor_map": {"student_id", "student_name", "counsellor_name", "counsellor_employee_id"},
    "subjects": {"course_code", "department", "year"},
    "attendance": {"student_id", "course_code", "conducted_classes", "attended_classes", "attendance_percentage"},
    "credit_progress": {"student_id", "program_type", "required_credits", "completed_credits"},
}


def _clean(value):
    if pd.isna(value):
        return ""
    text = str(value).strip()
    return text[:-2] if text.endswith(".0") else text


def _sheet(sheets, name):
    for key, value in sheets.items():
        if key.strip().lower() == name:
            return value
    return None


def _validate_master_attendance_values(conducted_value, attended_value, percentage_value):
    conducted = float(conducted_value)
    attended = float(attended_value)
    percentage = float(percentage_value)
    if not all(math.isfinite(value) for value in (conducted, attended, percentage)):
        raise ValueError("attendance values must be finite numbers")
    if conducted < 0 or attended < 0 or attended > conducted:
        raise ValueError("invalid conducted/attended class counts")
    if not conducted.is_integer() or not attended.is_integer():
        raise ValueError("conducted/attended class counts must be whole numbers")
    if not 0 <= percentage <= 100:
        raise ValueError("attendance percentage must be between 0 and 100")
    return conducted, attended, percentage


def _duplicates(values):
    clean_values = [_clean(value) for value in values]
    clean_values = [value for value in clean_values if value]
    return sorted({value for value in clean_values if clean_values.count(value) > 1})


@router.post("/preview")
async def preview_master_workbook(
    file: UploadFile = File(...),
    current_user=Depends(require_role("hod")),
):
    """Read-only validation. This endpoint never inserts, updates, or deletes database rows."""
    filename = Path(file.filename or "").name
    if Path(filename).suffix.lower() != ".xlsx":
        raise HTTPException(status_code=400, detail="Upload the master Excel workbook (.xlsx).")

    raw = await file.read(MAX_IMPORT_BYTES + 1)
    if not raw:
        raise HTTPException(status_code=400, detail="The uploaded workbook is empty.")
    if len(raw) > MAX_IMPORT_BYTES:
        raise HTTPException(status_code=413, detail="Workbook must be 10 MiB or smaller.")

    try:
        sheets = pd.read_excel(BytesIO(raw), sheet_name=None, dtype=object)
    except Exception:
        raise HTTPException(status_code=400, detail="Could not read the Excel workbook.")

    normalized = {}
    for sheet_name, frame in sheets.items():
        frame.columns = [str(column).strip().lower() for column in frame.columns]
        normalized[sheet_name.strip().lower()] = frame

    missing_sheets = [name for name in EXPECTED_COLUMNS if name not in normalized]
    if missing_sheets:
        raise HTTPException(
            status_code=400,
            detail={"message": "Workbook is missing required sheets.", "missing_sheets": missing_sheets},
        )

    schema_report = {}
    for name, required in EXPECTED_COLUMNS.items():
        frame = normalized[name]
        missing = sorted(required - set(frame.columns))
        schema_report[name] = {
            "rows": int(len(frame)),
            "missing_columns": missing,
            "valid_schema": not missing,
        }
    invalid_sheets = [name for name, item in schema_report.items() if not item["valid_schema"]]
    if invalid_sheets:
        raise HTTPException(
            status_code=400,
            detail={"message": "One or more sheets do not match the expected master workbook format.", "sheets": schema_report},
        )

    students_df = normalized["students"]
    parents_df = normalized["parents"]
    staff_df = normalized["staff"]
    mapping_df = normalized["student_counsellor_map"]
    subjects_df = normalized["subjects"]
    attendance_df = normalized["attendance"]
    credits_df = normalized["credit_progress"]

    student_keys = [_clean(v) for v in students_df["student_id"]]
    course_keys = [_clean(v) for v in subjects_df["course_code"]]
    attendance_student_keys = [_clean(v) for v in attendance_df["student_id"]]
    attendance_course_keys = [_clean(v) for v in attendance_df["course_code"]]

    student_duplicates = _duplicates(student_keys)
    course_duplicates = _duplicates(course_keys)
    mapping_duplicates = _duplicates(mapping_df["student_id"])
    attendance_pairs = [
        (student_id, course_id)
        for student_id, course_id in zip(attendance_student_keys, attendance_course_keys)
        if student_id and course_id
    ]
    duplicate_attendance_pairs = sorted({
        pair for pair in attendance_pairs if attendance_pairs.count(pair) > 1
    })

    empty_subject_names = int(sum(not _clean(v) for v in subjects_df.get("subject_name", [])))
    empty_student_names = int(sum(not _clean(v) for v in students_df["full_name"]))
    empty_parent_usernames = int(sum(not _clean(v) for v in parents_df["login_username"]))
    missing_counsellor_ids = int(sum(not _clean(v) for v in mapping_df["counsellor_employee_id"]))
    unverified_credit_rows = int(sum(
        not _clean(program) or pd.isna(completed)
        for program, completed in zip(credits_df["program_type"], credits_df["completed_credits"])
    ))

    invalid_attendance_rows = []
    for idx, row in attendance_df.iterrows():
        student_id = _clean(row["student_id"])
        course_code = _clean(row["course_code"])
        try:
            if not student_id or not course_code:
                raise ValueError("student ID or course code is blank")
            _validate_master_attendance_values(
                row["conducted_classes"], row["attended_classes"], row["attendance_percentage"]
            )
        except (TypeError, ValueError):
            invalid_attendance_rows.append(int(idx) + 2)

    db = SessionLocal()
    try:
        existing_students = {
            item[0] for item in db.query(Student.student_id).all()
        }
        existing_subject_codes = {
            item[0] for item in db.query(Subject.code).all()
        }
        existing_usernames = {
            item[0] for item in db.query(User.user_id).all()
        }
        existing_parent_student_ids = {
            item[0] for item in db.query(Parent.student_id).all()
        }
        existing_assignments = {
            item[0] for item in db.query(StudentCounsellorAssignment.student_id).all()
        }
        existing_student_ids = {
            item[0] for item in db.query(Student.id, Student.student_id).all()
        }
        existing_student_id_to_pk = {student_id: pk for pk, student_id in existing_student_ids}
        existing_counsellor_user_ids = {
            item[0] for item in db.query(User.user_id).join(Counsellor, Counsellor.user_id == User.id).all()
        }

        new_students = [key for key in student_keys if key and key not in existing_students]
        matched_students = [key for key in student_keys if key and key in existing_students]
        new_subjects = [key for key in course_keys if key and key not in existing_subject_codes]
        matched_subjects = [key for key in course_keys if key and key in existing_subject_codes]

        parent_links_missing = []
        for _, row in parents_df.iterrows():
            student_key = _clean(row["student_id"])
            if student_key not in existing_students and student_key not in set(student_keys):
                parent_links_missing.append(student_key)

        mapping_unresolved = []
        for _, row in mapping_df.iterrows():
            student_key = _clean(row["student_id"])
            employee_id = _clean(row["counsellor_employee_id"])
            if not employee_id:
                mapping_unresolved.append({"student_id": student_key, "reason": "Counsellor employee ID is blank"})
            elif employee_id not in existing_counsellor_user_ids:
                mapping_unresolved.append({"student_id": student_key, "reason": "Counsellor account not found; account creation is not part of preview"})

        attendance_unknown_students = sorted({
            sid for sid in attendance_student_keys
            if sid and sid not in existing_students and sid not in set(student_keys)
        })
        attendance_unknown_courses = sorted({
            cid for cid in attendance_course_keys
            if cid and cid not in existing_subject_codes and cid not in set(course_keys)
        })

        warnings = []
        if empty_subject_names:
            warnings.append("Subject names are blank. Subjects cannot be imported until names are verified.")
        if missing_counsellor_ids:
            warnings.append("Some counsellor mappings have no employee ID and must remain unresolved.")
        if unverified_credit_rows:
            warnings.append("Credit progress is incomplete; no credit records will be imported.")
        if empty_student_names:
            warnings.append("Some student names are blank.")
        if empty_parent_usernames:
            warnings.append("Some parent login usernames are blank; parent account provisioning needs review.")
        if invalid_attendance_rows:
            warnings.append("Attendance rows contain invalid values and must be corrected.")
        warnings.append("This is a read-only preview. No database records or passwords were changed.")

        return {
            "filename": filename,
            "mode": "READ_ONLY_PREVIEW",
            "database_write_performed": False,
            "sheets": schema_report,
            "summary": {
                "students": {"in_workbook": len(student_keys), "already_in_database": len(matched_students), "not_in_database": len(new_students), "duplicate_ids": len(student_duplicates)},
                "parents": {"in_workbook": len(parents_df), "parent_profiles_already_linked": sum(existing_student_id_to_pk.get(_clean(v)) in existing_parent_student_ids for v in parents_df["student_id"]), "missing_student_links": len(parent_links_missing)},
                "staff": {"in_workbook": len(staff_df), "login_usernames_already_in_database": sum(_clean(v) in existing_usernames for v in staff_df["login_username"])},
                "counsellor_mappings": {"in_workbook": len(mapping_df), "already_assigned_students": sum(existing_student_id_to_pk.get(_clean(v)) in existing_assignments for v in mapping_df["student_id"]), "unresolved": len(mapping_unresolved), "duplicate_student_ids": len(mapping_duplicates)},
                "subjects": {"in_workbook": len(course_keys), "already_in_database": len(matched_subjects), "not_in_database": len(new_subjects), "blank_subject_names": empty_subject_names, "duplicate_course_codes": len(course_duplicates)},
                "attendance": {"in_workbook": len(attendance_df), "unknown_student_ids": len(attendance_unknown_students), "unknown_course_codes": len(attendance_unknown_courses), "duplicate_student_course_pairs": len(duplicate_attendance_pairs), "invalid_rows": len(invalid_attendance_rows)},
                "credit_progress": {"in_workbook": len(credits_df), "rows_pending_verification": unverified_credit_rows, "will_be_imported": 0},
            },
            "details": {
                "duplicate_student_ids": student_duplicates[:20],
                "duplicate_course_codes": course_duplicates[:20],
                "duplicate_mapping_student_ids": mapping_duplicates[:20],
                "duplicate_attendance_pairs": [list(pair) for pair in duplicate_attendance_pairs[:20]],
                "unresolved_counsellor_mappings": mapping_unresolved[:20],
                "attendance_unknown_student_ids": attendance_unknown_students[:20],
                "attendance_unknown_course_codes": attendance_unknown_courses[:20],
                "invalid_attendance_excel_rows": invalid_attendance_rows[:20],
                "parent_rows_with_unknown_student_ids": parent_links_missing[:20],
            },
            "warnings": warnings,
            "next_step": "Review this report and correct missing or unverified data before enabling any write/import endpoint.",
        }
    finally:
        db.close()
        await file.close()
