import csv
import io
import json
import math
import re
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from app.database import SessionLocal
from app.models.student import Student
from app.models.user import User
from app.models.official_result_evidence import OfficialResultEvidence
from app.models.academic_audit_log import AcademicAuditLog
from app.utils.auth_utils import require_role

router = APIRouter(prefix="/hod/academics/results", tags=["HOD Official Result Evidence"])
MAX_BYTES = 15 * 1024 * 1024
META = ["University Id", "Student Name", "Academic Year", "Semester",
        "Attempt CREDITS", "OBTAINED CREDITS"]


def _number(value):
    if value is None or str(value).strip() == "":
        return None
    try:
        number = float(str(value).strip())
    except ValueError:
        raise ValueError(f"Expected a numeric credit value, got '{value}'.")
    if not math.isfinite(number):
        raise ValueError(f"Credit value must be finite, got '{value}'.")
    return number


def _parse_csv(filename, raw):
    if len(raw) > MAX_BYTES:
        raise ValueError("File exceeds the 15 MiB limit.")
    try:
        text = raw.decode("utf-8-sig")
        reader = csv.DictReader(io.StringIO(text))
    except Exception as exc:
        raise ValueError("CSV could not be decoded as UTF-8.") from exc
    headers = reader.fieldnames or []
    missing = [h for h in META if h not in headers]
    if missing:
        raise ValueError("Missing required result columns: " + ", ".join(missing))
    course_columns = [h for h in headers if h not in META and not h.startswith("Unnamed:")]
    if not course_columns:
        raise ValueError("No course result columns were found.")
    rows, errors = [], []
    seen = set()
    for row_number, source in enumerate(reader, start=2):
        sid = (source.get("University Id") or "").strip()
        year = (source.get("Academic Year") or "").strip()
        semester = (source.get("Semester") or "").strip()
        if not sid:
            errors.append({"source_row": row_number, "errors": ["University Id is blank."]})
            continue
        try:
            attempt = _number(source.get("Attempt CREDITS"))
            obtained = _number(source.get("OBTAINED CREDITS"))
        except ValueError as exc:
            errors.append({"source_row": row_number, "student_id": sid, "errors": [str(exc)]})
            continue
        student_courses = []
        for code in course_columns:
            raw_cell = (source.get(code) or "").strip()
            if not raw_cell:
                continue
            parts = [part.strip() for part in raw_cell.split("|")]
            grade = parts[0] if parts else None
            earned = None
            classification = None
            if len(parts) >= 2:
                try:
                    earned = _number(parts[1])
                except ValueError:
                    errors.append({"source_row": row_number, "student_id": sid,
                                   "course_code": code, "errors": ["Credits segment is not numeric."]})
                    continue
            if len(parts) >= 3:
                classification = "|".join(parts[2:]).strip() or None
            if not year or not semester:
                errors.append({"source_row": row_number, "student_id": sid,
                               "course_code": code, "errors": ["Academic Year and Semester are required."]})
                continue
            key = (sid, year, semester, code.strip().upper())
            if key in seen:
                errors.append({"source_row": row_number, "student_id": sid,
                               "course_code": code, "errors": ["Duplicate student-period-course row."]})
                continue
            seen.add(key)
            student_courses.append({
                "student_id": sid, "academic_year": year, "semester": semester,
                "course_code": code.strip().upper(), "raw_result_cell": raw_cell,
                "parsed_grade": grade or None, "parsed_earned_credits": earned,
                "raw_course_classification": classification, "attempt_credits": attempt,
                "obtained_credits_total": obtained, "source_row": row_number,
            })
        rows.extend(student_courses)
    if not rows and not errors:
        raise ValueError("The result CSV contains no course result records.")
    return rows, errors, len(course_columns)


@router.post("/preview")
async def preview_official_results(file: UploadFile = File(...), actor=Depends(require_role("hod"))):
    filename = Path(file.filename or "").name
    raw = await file.read(MAX_BYTES + 1)
    if not filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Upload the original university result CSV.")
    try:
        rows, errors, course_columns = _parse_csv(filename, raw)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    db = SessionLocal()
    try:
        known = {sid for (sid,) in db.query(Student.student_id).all()}
        for row in rows:
            if row["student_id"] not in known:
                errors.append({"source_row": row["source_row"], "student_id": row["student_id"],
                               "course_code": row["course_code"],
                               "errors": ["Student ID is not present in the student roster."]})
        return {"filename": filename, "course_columns": course_columns,
                "course_result_rows": len(rows), "invalid_rows": len(errors),
                "preview": rows[:100], "errors": errors[:100],
                "note": "Preview only. Raw university result evidence is not converted into registrations, marks, backlogs, degree categories, or eligibility."}
    finally:
        db.close()


@router.post("/import")
async def import_official_results(file: UploadFile = File(...), reason: str = "",
                                  actor=Depends(require_role("hod"))):
    if len(reason.strip()) < 8:
        raise HTTPException(status_code=422, detail="Provide an import reason of at least 8 characters.")
    filename = Path(file.filename or "").name
    raw = await file.read(MAX_BYTES + 1)
    if not filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Upload the original university result CSV.")
    try:
        rows, errors, _ = _parse_csv(filename, raw)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.user_id == actor["user_id"]).first()
        if not user:
            raise HTTPException(status_code=401, detail="HOD account not found.")
        students = {s.student_id: s for s in db.query(Student).all()}
        for row in rows:
            if row["student_id"] not in students:
                errors.append({"source_row": row["source_row"], "student_id": row["student_id"],
                               "errors": ["Student ID is not present in the student roster."]})
        if errors:
            raise HTTPException(status_code=409, detail={"message": "No result rows imported; resolve all errors first.",
                                                        "invalid_rows": len(errors), "errors": errors[:100]})
        # Re-imports are idempotent only when the existing official evidence is identical.
        # Conflicting result cells must be reviewed; never silently keep stale evidence.
        conflicts = []
        skipped = 0
        for row in rows:
            student = students[row["student_id"]]
            exists = db.query(OfficialResultEvidence).filter(
                OfficialResultEvidence.student_id == student.id,
                OfficialResultEvidence.academic_year == row["academic_year"],
                OfficialResultEvidence.semester == row["semester"],
                OfficialResultEvidence.course_code == row["course_code"]).first()
            if exists:
                same = (
                    exists.raw_result_cell == row["raw_result_cell"]
                    and exists.parsed_grade == row["parsed_grade"]
                    and exists.parsed_earned_credits == row["parsed_earned_credits"]
                    and exists.raw_course_classification == row["raw_course_classification"]
                    and exists.attempt_credits == row["attempt_credits"]
                    and exists.obtained_credits_total == row["obtained_credits_total"]
                )
                if same:
                    skipped += 1
                else:
                    conflicts.append({"source_row": row["source_row"], "student_id": row["student_id"],
                        "course_code": row["course_code"], "academic_year": row["academic_year"],
                        "semester": row["semester"], "error": "Existing official result evidence differs from this source row. HOD review is required."})
        if conflicts:
            raise HTTPException(status_code=409, detail={"message": "No result rows imported; conflicting existing evidence must be reviewed.",
                "conflicting_rows": len(conflicts), "conflicts": conflicts[:100]})
        created = 0
        for row in rows:
            student = students[row["student_id"]]
            exists = db.query(OfficialResultEvidence).filter(
                OfficialResultEvidence.student_id == student.id,
                OfficialResultEvidence.academic_year == row["academic_year"],
                OfficialResultEvidence.semester == row["semester"],
                OfficialResultEvidence.course_code == row["course_code"]).first()
            if exists:
                continue
            record = OfficialResultEvidence(
                student_id=student.id, academic_year=row["academic_year"],
                semester=row["semester"], course_code=row["course_code"],
                raw_result_cell=row["raw_result_cell"], parsed_grade=row["parsed_grade"],
                parsed_earned_credits=row["parsed_earned_credits"],
                raw_course_classification=row["raw_course_classification"],
                attempt_credits=row["attempt_credits"],
                obtained_credits_total=row["obtained_credits_total"],
                source_file=filename, source_sheet="CSV", source_row=row["source_row"])
            db.add(record)
            db.flush()
            db.add(AcademicAuditLog(actor_user_id=user.id, action="IMPORT",
                entity_type="OFFICIAL_RESULT_EVIDENCE", entity_id=record.id,
                reason=reason.strip(), before_json=None,
                after_json=json.dumps({"student_id": row["student_id"], "course_code": row["course_code"],
                    "academic_year": row["academic_year"], "semester": row["semester"],
                    "raw_result_cell": row["raw_result_cell"], "source_row": row["source_row"]},
                    ensure_ascii=False)))
            created += 1
        db.commit()
        return {"status": "IMPORTED", "created": created, "already_present": skipped,
                "registrations_created": 0, "official_marks_created": 0,
                "degree_categories_changed": 0, "eligibility_calculated": False}
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


@router.get("/student/{student_id}")
def get_student_result_evidence(student_id: str, actor=Depends(require_role("hod"))):
    db = SessionLocal()
    try:
        student = db.query(Student).filter(Student.student_id == student_id.strip()).first()
        if not student:
            raise HTTPException(status_code=404, detail="Student not found.")
        rows = db.query(OfficialResultEvidence).filter(
            OfficialResultEvidence.student_id == student.id).order_by(
                OfficialResultEvidence.academic_year, OfficialResultEvidence.semester,
                OfficialResultEvidence.course_code).all()
        return {"student_id": student.student_id, "records": [{
            "academic_year": r.academic_year, "semester": r.semester,
            "course_code": r.course_code, "raw_result_cell": r.raw_result_cell,
            "grade_as_reported": r.parsed_grade, "earned_credits_as_reported": r.parsed_earned_credits,
            "course_classification_as_reported": r.raw_course_classification,
            "attempt_credits_total": r.attempt_credits,
            "obtained_credits_total": r.obtained_credits_total,
            "source_file": r.source_file, "source_row": r.source_row,
        } for r in rows]}
    finally:
        db.close()
