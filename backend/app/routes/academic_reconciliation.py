"""Read-only comparison of registered courses with imported official result evidence."""
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_
from app.database import SessionLocal
from app.models.student import Student
from app.models.user import User
from app.models.academic_profile import AcademicProfile
from app.models.student_course_registration import StudentCourseRegistration
from app.models.official_result_evidence import OfficialResultEvidence
from app.utils.auth_utils import require_role

router = APIRouter(prefix="/hod/academics", tags=["HOD Academic Reconciliation"])

@router.get("/result-registration-reconciliation")
def result_registration_reconciliation(academic_year: Optional[str] = None, semester: Optional[str] = None, category: Optional[str] = None, specialization: Optional[str] = None, search: Optional[str] = None, page: int = Query(1, ge=1), page_size: int = Query(25, ge=1, le=100), actor=Depends(require_role("hod"))):
    db = SessionLocal()
    try:
        query = db.query(Student).filter(Student.department.in_(["IoT", "Internet of Things"])).outerjoin(AcademicProfile, AcademicProfile.student_id == Student.id)
        if category:
            value = category.strip().upper()
            if value not in {"REGULAR", "HONORS", "EXPERIENTIAL"}:
                raise HTTPException(status_code=422, detail="Unsupported degree category.")
            query = query.filter(AcademicProfile.current_academic_category == value)
        if specialization:
            query = query.filter(AcademicProfile.specialization == specialization.strip())
        if search:
            term = "%" + search.strip() + "%"
            query = query.join(User, User.id == Student.user_id).filter(or_(Student.student_id.ilike(term), User.name.ilike(term)))
        total = query.count()
        students = query.order_by(Student.student_id).offset((page - 1) * page_size).limit(page_size).all()
        user_ids = [x.user_id for x in students]
        users = {u.id: u for u in db.query(User).filter(User.id.in_(user_ids)).all()} if user_ids else {}
        page_totals = {"students_on_page": len(students), "matched_course_records": 0, "result_without_registration": 0, "registration_without_result": 0}
        output = []
        for student in students:
            regq = db.query(StudentCourseRegistration).filter(StudentCourseRegistration.student_id == student.id)
            evq = db.query(OfficialResultEvidence).filter(OfficialResultEvidence.student_id == student.id)
            if academic_year:
                regq = regq.filter(StudentCourseRegistration.academic_year == academic_year)
                evq = evq.filter(OfficialResultEvidence.academic_year == academic_year)
            if semester:
                regq = regq.filter(StudentCourseRegistration.semester == semester)
                evq = evq.filter(OfficialResultEvidence.semester == semester)
            regs = regq.order_by(StudentCourseRegistration.academic_year, StudentCourseRegistration.semester, StudentCourseRegistration.course_code_snapshot).all()
            evs = evq.order_by(OfficialResultEvidence.academic_year, OfficialResultEvidence.semester, OfficialResultEvidence.course_code).all()
            rm = {(x.academic_year, x.semester, x.course_code_snapshot.strip().upper()): x for x in regs}
            em = {(x.academic_year, x.semester, x.course_code.strip().upper()): x for x in evs}
            rows = []
            matched = no_reg = no_result = 0
            for key in sorted(set(rm) | set(em)):
                reg, ev = rm.get(key), em.get(key)
                status = "MATCHED" if reg and ev else "RESULT_WITHOUT_REGISTRATION" if ev else "REGISTRATION_WITHOUT_RESULT"
                if status == "MATCHED": matched += 1
                elif status == "RESULT_WITHOUT_REGISTRATION": no_reg += 1
                else: no_result += 1
                rows.append({"academic_year": key[0], "semester": key[1], "course_code": key[2], "reconciliation_status": status,
                    "registration": ({"registration_id": reg.id, "course_name": reg.course_title_snapshot, "credits": reg.applicable_credits, "registration_status": reg.registration_status} if reg else None),
                    "official_result": ({"raw_result_cell": ev.raw_result_cell, "grade_as_reported": ev.parsed_grade, "earned_credits_as_reported": ev.parsed_earned_credits, "classification_as_reported": ev.raw_course_classification, "source_file": ev.source_file, "source_row": ev.source_row} if ev else None),
                    "review_required": status != "MATCHED", "interpretation": "Records match by student, academic year, semester and course code." if status == "MATCHED" else "University result exists but no matching registration was imported. Verify source coverage." if status == "RESULT_WITHOUT_REGISTRATION" else "Registration exists but no matching university result evidence was imported. Verify result publication and source coverage."})
            page_totals["matched_course_records"] += matched
            page_totals["result_without_registration"] += no_reg
            page_totals["registration_without_result"] += no_result
            u = users.get(student.user_id)
            output.append({"student_id": student.student_id, "student_name": u.name if u else None, "matched_course_records": matched, "result_without_registration": no_reg, "registration_without_result": no_result, "courses": rows})
        return {"filters": {"academic_year": academic_year, "semester": semester, "category": category, "specialization": specialization, "search": search}, "page_summary": page_totals, "pagination": {"page": page, "page_size": page_size, "total_students": total, "pages": (total + page_size - 1) // page_size}, "students": output,
            "data_note": "This is a source reconciliation report only. A mismatch does not establish a backlog, detention, missing curriculum requirement or eligibility decision. Only imported records are compared; absent source data is not treated as a failure."}
    finally:
        db.close()
