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

def _existing_course_matches(course, item):
    credit_field = "honors_credits" if item["degree_category"] == "HONORS" else "regular_credits"
    existing_credits = getattr(course, credit_field)
    return (
        course.course_name == item["course_name"]
        and course.course_category == item["course_category"]
        and (existing_credits is None or existing_credits == item["credits"])
    )


def _existing_mapping_matches(existing, item):
    return (
        existing.course_category == item["course_category"]
        and existing.course_name == item["course_name"]
        and existing.credits == item["credits"]
    )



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
    header_rows = sheet.iter_rows(min_row=1, max_row=1, values_only=True)
    try:
        header_row = next(header_rows)
    except StopIteration:
        workbook.close()
        raise ValueError(f"Required sheet '{SHEET_NAME}' is empty.")
    header = [str(v).strip() if v is not None else "" for v in header_row]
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
        except (TypeError, ValueError, OverflowError):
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


@router.get("/specialization-mappings")
def list_specialization_mappings(
    specialization: Optional[str] = None,
    degree_category: Optional[str] = None,
    course_category: Optional[str] = None,
    actor=Depends(require_role("hod")),
):
    db = SessionLocal()
    try:
        query = db.query(SpecializationCourseMapping)
        if specialization:
            query = query.filter(SpecializationCourseMapping.specialization == specialization.strip())
        if degree_category:
            value = degree_category.strip().upper()
            if value not in {"REGULAR", "HONORS"}:
                raise HTTPException(status_code=422, detail="degree_category must be Regular or Honors.")
            query = query.filter(SpecializationCourseMapping.degree_category == value)
        if course_category:
            value = course_category.strip().upper()
            if value not in {"PE-1", "PE-2", "PE-3", "SDC"}:
                raise HTTPException(status_code=422, detail="Unsupported course category.")
            query = query.filter(SpecializationCourseMapping.course_category == value)
        rows = query.order_by(
            SpecializationCourseMapping.specialization,
            SpecializationCourseMapping.course_category,
            SpecializationCourseMapping.course_code,
        ).limit(500).all()
        return {
            "count": len(rows),
            "mappings": [{
                "id": row.id, "specialization": row.specialization,
                "course_category": row.course_category, "course_code": row.course_code,
                "course_name": row.course_name, "degree_category": row.degree_category,
                "credits": row.credits, "curriculum_version": row.curriculum_version,
                "source_file": row.source_file, "source_sheet": row.source_sheet,
                "source_row": row.source_row,
            } for row in rows],
        }
    finally:
        db.close()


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
        # Preflight every existing mapping before writing anything. Identical
        # re-imports are safe; differing source evidence must be reviewed.
        conflicts = []
        existing_mappings = {}
        for item in rows:
            existing = db.query(SpecializationCourseMapping).filter(
                SpecializationCourseMapping.specialization == item["specialization"],
                SpecializationCourseMapping.course_code == item["course_code"],
                SpecializationCourseMapping.degree_category == item["degree_category"],
                SpecializationCourseMapping.curriculum_version == "Y23",
            ).first()
            if existing:
                existing_mappings[(item["specialization"], item["course_code"], item["degree_category"])] = existing
                if not _existing_mapping_matches(existing, item):
                    conflicts.append({
                        "specialization": item["specialization"],
                        "course_code": item["course_code"],
                        "degree_category": item["degree_category"],
                        "existing": {
                            "course_category": existing.course_category,
                            "course_name": existing.course_name,
                            "credits": existing.credits,
                        },
                        "incoming": {
                            "course_category": item["course_category"],
                            "course_name": item["course_name"],
                            "credits": item["credits"],
                        },
                    })
        if conflicts:
            raise HTTPException(status_code=409, detail={
                "message": "Existing curriculum mappings differ from the uploaded source; no records imported.",
                "conflicting_rows": len(conflicts),
                "conflicts": conflicts[:100],
            })

        created, skipped = 0, 0
        for item in rows:
            mapping_key = (item["specialization"], item["course_code"], item["degree_category"])
            if mapping_key in existing_mappings:
                skipped += 1
                continue
            course = db.query(AcademicCourse).filter(AcademicCourse.course_code == item["course_code"]).first()
            if course and not _existing_course_matches(course, item):
                raise HTTPException(status_code=409, detail={
                    "message": "Course catalogue entry conflicts with the uploaded curriculum mapping; no records imported.",
                    "course_code": item["course_code"],
                    "catalogue": {
                        "course_name": course.course_name,
                        "course_category": course.course_category,
                        "regular_credits": course.regular_credits,
                        "honors_credits": course.honors_credits,
                    },
                    "incoming": {
                        "course_name": item["course_name"],
                        "course_category": item["course_category"],
                        "degree_category": item["degree_category"],
                        "credits": item["credits"],
                    },
                })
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
            else:
                credit_field = "honors_credits" if item["degree_category"] == "HONORS" else "regular_credits"
                if getattr(course, credit_field) is None:
                    setattr(course, credit_field, item["credits"])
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
