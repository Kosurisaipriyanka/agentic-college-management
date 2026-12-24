from io import BytesIO
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from openpyxl import load_workbook

from app.database import SessionLocal
from app.models.academic_course import AcademicCourse
from app.models.academic_audit_log import AcademicAuditLog
from app.models.specialization_course_mapping import SpecializationCourseMapping
from app.models.user import User
from app.utils.auth_utils import require_role

router = APIRouter(prefix="/hod/academics/curriculum", tags=["HOD Curriculum Mapping"])
MAX_UPLOAD_BYTES = 5 * 1024 * 1024
SHEET_NAME = "Specialization Courses"
REQUIRED_HEADERS = ["Specialization", "Course Category", "Course Code", "Course Name", "Course Type", "Credits"]


def _read_mapping_rows(filename: str, raw: bytes):
    if len(raw) > MAX_UPLOAD_BYTES:
        raise ValueError("File exceeds the 5 MiB limit.")
    if not filename.lower().endswith(".xlsx"):
        raise ValueError("Upload the verified .xlsx specialization mapping workbook.")
    try:
        workbook = load_workbook(BytesIO(raw), read_only=True, data_only=True)
    except Exception as exc:
        raise ValueError("The uploaded workbook could not be opened.") from exc
    if SHEET_NAME not in workbook.sheetnames:
        raise ValueError(f"Required sheet '{SHEET_NAME}' was not found.")
    sheet = workbook[SHEET_NAME]
    header = [str(v).strip() if v is not None else "" for v in next(sheet.iter_rows(min_row=1, max_row=1, values_only=True))]
    positions = {name: header.index(name) for name in REQUIRED_HEADERS if name in header}
    missing = [name for name in REQUIRED_HEADERS if name not in positions]
    if missing:
        raise ValueError("Missing required columns: " + ", ".join(missing))
    rows, errors = [], []
    current_specialization = None
    for row_number, values in enumerate(sheet.iter_rows(min_row=2, values_only=True), start=2):
        values = list(values)
        raw_code = values[positions["Course Code"]] if positions["Course Code"] < len(values) else None
        raw_specialization = values[positions["Specialization"]] if positions["Specialization"] < len(values) else None
        if raw_specialization:
            label = str(raw_specialization).strip()
            if label.upper().startswith("SPECIALIZATION:"):
                label = label.split(":", 1)[1].strip()
            if label and label.upper() not in ("NAN", "NONE"):
                current_specialization = label
        if not raw_code:
            continue
        item = {
            "specialization": current_specialization,
            "course_category": str(values[positions["Course Category"]] or "").strip().upper(),
            "course_code": str(raw_code).strip().upper(),
            "course_name": str(values[positions["Course Name"]] or "").strip(),
            "course_type": str(values[positions["Course Type"]] or "").strip().upper(),
            "credits": values[positions["Credits"]],
            "source_row": row_number,
        }
        problems = []
        if not item["specialization"]: problems.append("Specialization is missing.")
        if item["course_category"] not in {"PE-1", "PE-2", "PE-3", "SDC"}: problems.append("Unsupported course category.")
        if item["course_type"] not in {"REGULAR", "HONORS"}: problems.append("Course Type must be Regular or Honors.")
        if not item["course_name"]: problems.append("Course name is missing.")
        try:
            credits = int(item["credits"])
            if credits < 0 or credits > 30: raise ValueError()
            item["credits"] = credits
        except (TypeError, ValueError):
            problems.append("Credits must be a whole number between 0 and 30.")
        if problems:
            errors.append({"source_row": row_number, "course_code": item["course_code"], "errors": problems})
        else:
            item["degree_category"] = "HONORS" if item.pop("course_type") == "HONORS" else "REGULAR"
            rows.append(item)
    workbook.close()
    seen = set()
    for item in rows:
        key = (item["specialization"].casefold(), item["course_code"], item["degree_category"])
        if key in seen:
            errors.append({"source_row": item["source_row"], "course_code": item["course_code"], "errors": ["Duplicate mapping in uploaded workbook."]})
        seen.add(key)
    return rows, errors


@router.post("/specialization-mappings/preview")
async def preview_specialization_mappings(file: UploadFile = File(...), actor=Depends(require_role("hod"))):
    filename = Path(file.filename or "").name
    raw = await file.read(MAX_UPLOAD_BYTES + 1)
    try:
        rows, errors = _read_mapping_rows(filename, raw)
        return {
            "filename": filename, "sheet": SHEET_NAME, "curriculum_version": "Y23",
            "valid_rows": len(rows), "invalid_rows": len(errors),
            "rows": rows[:100], "errors": errors[:100],
            "note": "Preview only. No curriculum or student records have been changed.",
        }
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/specialization-mappings/import")
async def import_specialization_mappings(file: UploadFile = File(...), reason: str = "", actor=Depends(require_role("hod"))):
    if len(reason.strip()) < 8:
        raise HTTPException(status_code=422, detail="Provide an import reason of at least 8 characters.")
    filename = Path(file.filename or "").name
    raw = await file.read(MAX_UPLOAD_BYTES + 1)
    try:
        rows, errors = _read_mapping_rows(filename, raw)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    if errors:
        raise HTTPException(status_code=409, detail={"message": "Correct all invalid rows before importing.", "invalid_rows": len(errors), "errors": errors[:100]})
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.user_id == actor["user_id"]).first()
        if not user:
            raise HTTPException(status_code=401, detail="HOD account not found.")
        created, skipped = 0, 0
        for item in rows:
            exists = db.query(SpecializationCourseMapping).filter(
                SpecializationCourseMapping.specialization == item["specialization"],
                SpecializationCourseMapping.course_code == item["course_code"],
                SpecializationCourseMapping.degree_category == item["degree_category"],
                SpecializationCourseMapping.curriculum_version == "Y23",
            ).first()
            if exists:
                skipped += 1
                continue
            course = db.query(AcademicCourse).filter(AcademicCourse.course_code == item["course_code"]).first()
            if not course:
                course = AcademicCourse(
                    course_code=item["course_code"], course_name=item["course_name"],
                    course_category=item["course_category"], course_type=item["degree_category"],
                    regular_credits=item["credits"] if item["degree_category"] == "REGULAR" else None,
                    honors_credits=item["credits"] if item["degree_category"] == "HONORS" else None,
                    curriculum_version="Y23", is_active=True,
                )
                db.add(course)
                db.flush()
            mapping = SpecializationCourseMapping(
                course_id=course.id, specialization=item["specialization"],
                course_category=item["course_category"], course_code=item["course_code"],
                course_name=item["course_name"], degree_category=item["degree_category"],
                credits=item["credits"], curriculum_version="Y23",
                source_file=filename, source_sheet=SHEET_NAME, source_row=item["source_row"],
            )
            db.add(mapping)
            db.flush()
            db.add(AcademicAuditLog(
                actor_user_id=user.id, action="IMPORT", entity_type="SPECIALIZATION_COURSE_MAPPING",
                entity_id=mapping.id, reason=reason.strip(), before_json=None,
                after_json=__import__("json").dumps({
                    "specialization": item["specialization"], "course_code": item["course_code"],
                    "course_category": item["course_category"], "degree_category": item["degree_category"],
                    "credits": item["credits"], "source_file": filename, "source_row": item["source_row"],
                }),
            ))
            created += 1
        db.commit()
        return {"status": "IMPORTED", "created": created, "already_present": skipped, "audit_recorded": True,
                "curriculum_version": "Y23", "student_categories_changed": 0}
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
