import json
from io import BytesIO
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from openpyxl import load_workbook

from app.database import SessionLocal
from app.models.student import Student
from app.models.user import User
from app.models.academic_audit_log import AcademicAuditLog
from app.models.student_specialization_completion import StudentSpecializationCompletion
from app.utils.auth_utils import require_role

router = APIRouter(prefix="/hod/academics/specializations", tags=["HOD Student Specialization Evidence"])
MAX_BYTES = 5 * 1024 * 1024
SHEET = "Completed Specialization Courses"
HEADERS = ["Student ID", "Student Name", "Specialization", "Course Category",
           "Course Type", "Course Code", "Course Name", "Grade", "Earned Credits",
           "Category Evidence"]


def _parse(filename, raw):
    if len(raw) > MAX_BYTES:
        raise ValueError("File exceeds the 5 MiB limit.")
    if not filename.lower().endswith(".xlsx"):
        raise ValueError("Upload the .xlsx completed specialization workbook.")
    try:
        wb = load_workbook(BytesIO(raw), read_only=True, data_only=True)
    except Exception as exc:
        raise ValueError("Workbook could not be opened.") from exc
    if SHEET not in wb.sheetnames:
        raise ValueError(f"Required sheet '{SHEET}' was not found.")
    ws = wb[SHEET]
    rows_iter = ws.iter_rows(values_only=True)
    try:
        header_row = next(rows_iter)
    except StopIteration:
        wb.close()
        raise ValueError(f"Required sheet '{SHEET}' is empty.")
    header = [str(v).strip() if v is not None else "" for v in header_row]
    missing = [h for h in HEADERS if h not in header]
    if missing:
        wb.close()
        raise ValueError("Missing columns: " + ", ".join(missing))
    pos = {h: header.index(h) for h in HEADERS}
    parsed, errors, seen = [], [], set()
    for rowno, values in enumerate(rows_iter, start=2):
        values = list(values)
        def val(name):
            i = pos[name]
            return values[i] if i < len(values) else None
        if not val("Student ID") and not val("Course Code"):
            continue
        item = {h: (str(val(h)).strip() if val(h) is not None else "") for h in HEADERS}
        problems = []
        if not item["Student ID"]: problems.append("Student ID is missing.")
        if not item["Specialization"]: problems.append("Specialization is missing.")
        if item["Course Category"].upper() not in {"PE-1", "PE-2", "PE-3", "SDC"}:
            problems.append("Unsupported course category.")
        if item["Course Type"].upper() not in {"REGULAR", "ADVANCED"}:
            problems.append("Course Type must match the source label Regular or Advanced.")
        if not item["Course Code"] or not item["Course Name"]:
            problems.append("Course code and course name are required.")
        try:
            credits = int(float(item["Earned Credits"]))
            if credits <= 0 or float(item["Earned Credits"]) != credits:
                raise ValueError()
            item["Earned Credits"] = credits
        except (TypeError, ValueError, OverflowError):
            problems.append("Earned Credits must be a positive whole number.")
        if not item["Category Evidence"]:
            problems.append("Category evidence text is required.")
        key = (item["Student ID"], item["Course Code"].upper())
        if key in seen:
            problems.append("Duplicate student-course row in source.")
        seen.add(key)
        if problems:
            errors.append({"source_row": rowno, "student_id": item["Student ID"],
                            "course_code": item["Course Code"], "errors": problems})
        else:
            item["Course Code"] = item["Course Code"].upper()
            parsed.append({"source_row": rowno, "data": item})
    wb.close()
    return parsed, errors


@router.post("/completed-courses/preview")
async def preview_completed_courses(file: UploadFile = File(...), actor=Depends(require_role("hod"))):
    filename = Path(file.filename or "").name
    raw = await file.read(MAX_BYTES + 1)
    try:
        rows, errors = _parse(filename, raw)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    db = SessionLocal()
    try:
        known = {sid for (sid,) in db.query(Student.student_id).all()}
        for row in rows:
            if row["data"]["Student ID"] not in known:
                errors.append({"source_row": row["source_row"], "student_id": row["data"]["Student ID"],
                               "course_code": row["data"]["Course Code"],
                               "errors": ["Student ID is not present in the student roster."]})
        return {"filename": filename, "sheet": SHEET, "curriculum_version": "Y23",
                "valid_rows": len(rows) - sum(1 for e in errors if any("roster" in x for x in e["errors"])),
                "invalid_rows": len(errors), "preview": rows[:100], "errors": errors[:100],
                "important": "This imports completed-course evidence only. It does not set or change official degree category, marks, registrations, or eligibility."}
    finally:
        db.close()


@router.post("/completed-courses/import")
async def import_completed_courses(file: UploadFile = File(...), reason: str = "",
                                   actor=Depends(require_role("hod"))):
    if len(reason.strip()) < 8:
        raise HTTPException(status_code=422, detail="Provide an import reason of at least 8 characters.")
    filename = Path(file.filename or "").name
    raw = await file.read(MAX_BYTES + 1)
    try:
        rows, errors = _parse(filename, raw)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.user_id == actor["user_id"]).first()
        if not user:
            raise HTTPException(status_code=401, detail="HOD account not found.")
        students = {s.student_id: s for s in db.query(Student).all()}
        for row in rows:
            if row["data"]["Student ID"] not in students:
                errors.append({"source_row": row["source_row"], "student_id": row["data"]["Student ID"],
                               "errors": ["Student ID is not present in the student roster."]})
        if errors:
            raise HTTPException(status_code=409, detail={"message": "No records imported; fix all invalid rows.",
                                                        "invalid_rows": len(errors), "errors": errors[:100]})
        created, skipped = 0, 0
        for row in rows:
            d = row["data"]
            existing = db.query(StudentSpecializationCompletion).filter(
                StudentSpecializationCompletion.student_id == students[d["Student ID"]].id,
                StudentSpecializationCompletion.course_code == d["Course Code"],
                StudentSpecializationCompletion.curriculum_version == "Y23").first()
            if existing:
                same = (existing.specialization == d["Specialization"] and
                        existing.course_category == d["Course Category"].upper() and
                        existing.course_type == d["Course Type"].upper() and
                        existing.course_name == d["Course Name"] and
                        existing.grade == (d["Grade"] or None) and
                        existing.earned_credits == d["Earned Credits"] and
                        existing.category_evidence == d["Category Evidence"])
                if not same:
                    raise HTTPException(status_code=409, detail={"message": "Conflicting existing completed-course evidence; no records imported.", "student_id": d["Student ID"], "course_code": d["Course Code"]})
                skipped += 1
                continue
            record = StudentSpecializationCompletion(
                student_id=students[d["Student ID"]].id,
                specialization=d["Specialization"], course_category=d["Course Category"].upper(),
                course_type=d["Course Type"].upper(), course_code=d["Course Code"],
                course_name=d["Course Name"], grade=d["Grade"] or None,
                earned_credits=d["Earned Credits"], category_evidence=d["Category Evidence"],
                curriculum_version="Y23", source_file=filename, source_sheet=SHEET,
                source_row=row["source_row"])
            db.add(record)
            db.flush()
            db.add(AcademicAuditLog(actor_user_id=user.id, action="IMPORT",
                entity_type="STUDENT_SPECIALIZATION_COMPLETION", entity_id=record.id,
                reason=reason.strip(), before_json=None,
                after_json=json.dumps({"student_id": d["Student ID"], "course_code": d["Course Code"],
                    "course_type_source_label": d["Course Type"], "category_evidence": d["Category Evidence"],
                    "earned_credits": d["Earned Credits"], "source_file": filename,
                    "source_row": row["source_row"]}, ensure_ascii=False)))
            created += 1
        db.commit()
        return {"status": "IMPORTED", "created": created, "already_present": skipped,
                "student_categories_changed": 0, "official_eligibility_calculated": False}
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


@router.get("/completed-courses")
def list_completed_courses(student_id: str | None = None, specialization: str | None = None,
                           actor=Depends(require_role("hod"))):
    db = SessionLocal()
    try:
        query = db.query(StudentSpecializationCompletion, Student).join(
            Student, Student.id == StudentSpecializationCompletion.student_id)
        if student_id:
            query = query.filter(Student.student_id == student_id.strip())
        if specialization:
            query = query.filter(StudentSpecializationCompletion.specialization == specialization.strip())
        rows = query.order_by(Student.student_id, StudentSpecializationCompletion.course_code).limit(1000).all()
        return {"count": len(rows), "records": [{
            "student_id": student.student_id, "specialization": rec.specialization,
            "course_category": rec.course_category, "course_type_source_label": rec.course_type,
            "course_code": rec.course_code, "course_name": rec.course_name,
            "grade": rec.grade, "earned_credits": rec.earned_credits,
            "category_evidence": rec.category_evidence,
            "curriculum_version": rec.curriculum_version,
            "source_file": rec.source_file, "source_sheet": rec.source_sheet,
            "source_row": rec.source_row
        } for rec, student in rows]}
    finally:
        db.close()
