"""Read-only reconciliation of university result evidence against registered courses.

A mismatch is a data-review flag only. It is not proof of a backlog, detention,
missing curriculum requirement, or student ineligibility.
"""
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
def result_registration_reconciliation(
    academic_year: Optional[str] = None,
    semester: Optional[str] = None,
    category: Optional[str] = None,
    specialization: Optional[str] = None,
    search: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    actor=Depends(require_role("hod")),
):
    db = SessionLocal()
    try:
        query = db.query(Student).filter(
            Student.department.in_(["IoT", "Internet of Things"])
        ).outerjoin(AcademicProfile, AcademicProfile.student_id == Student.id)
        if category:
            value = category.strip().upper()
            if value not in {"REGULAR", "HONORS", "EXPERIENTIAL"}:
                raise HTTPException(status_code=422, detail="Unsupported degree category.")
            query = query.filter(AcademicProfile.current_academic_category == value)
        if specialization:
            query = query.filter(AcademicProfile.specialization == specialization.strip())
        if search:
            term = "%" + search.strip() + "%"
            query = query.outerjoin(User, User.id == Student.user_id).filter(
                or_(Student.student_id.ilike(term), User.name.ilike(term))
            )

        total = query.count()
        students = query.order_by(Student.student_id).offset(
            (page - 1) * page_size
        ).limit(page_size).all()

        result = []
        totals = {
            "students": total,
            "matched_course_records": 0,
            "result_without_registration": 0,
            "registration_without_result": 0,
        }

        for student in students:
            reg_query = db.query(StudentCourseRegistration).filter(
                StudentCourseRegistration.student_id == student.id
            )
            evidence_query = db.query(OfficialResultEvidence).filter(
                OfficialResultEvidence.student_id == student.id
            )
            if academic_year:
                reg_query = reg_query.filter(
                    StudentCourseRegistration.academic_year == academic_year
                )
                evidence_query = evidence_query.filter(
                    OfficialResultEvidence.academic_year == academic_year
                )
            if semester:
                reg_query = reg_query.filter(
                    StudentCourseRegistration.semester == semester
                )
                evidence_query = evidence_query.filter(
                    OfficialResultEvidence.semester == semester
                )

            registrations = reg_query.order_by(
                StudentCourseRegistration.academic_year,
                StudentCourseRegistration.semester,
                StudentCourseRegistration.course_code_snapshot,
            ).all()
            evidence = evidence_query.order_by(
                OfficialResultEvidence.academic_year,
                OfficialResultEvidence.semester,
                OfficialResultEvidence.course_code,
            ).all()

            reg_map = {
                (r.academic_year, r.semester, r.course_code_snapshot.strip().upper()): r
                for r in registrations
            }
            evidence_map = {
                (r.academic_year, r.semester, r.course_code.strip().upper()): r
                for r in evidence
            }
            keys = sorted(set(reg_map) | set(evidence_map))
            course_rows = []
            matched = without_registration = without_result = 0

            for key in keys:
                registration = reg_map.get(key)
                official = evidence_map.get(key)
                if registration and official:
                    status = "MATCHED"
                    matched += 1
                elif official:
                    status = "RESULT_WITHOUT_REGISTRATION"
                    without_registration += 1
                else:
                    status = "REGISTRATION_WITHOUT_RESULT"
                    without_result += 1

                course_rows.append({
                    "academic_year": key[0],
                    "semester": key[1],
                    "course_code": key[2],
                    "reconciliation_status": status,
                    "registration": ({
                        "registration_id": registration.id,
                        "course_name": registration.course_title_snapshot,
                        "credits": registration.applicable_credits,
                        "registration_status": registration.registration_status,
                    } if registration else None),
                    "official_result": ({
                        "raw_result_cell": official.raw_result_cell,
                        "grade_as_reported": official.parsed_grade,
                        "earned_credits_as_reported": official.parsed_earned_credits,
                        "classification_as_reported": official.raw_course_classification,
                        "source_file": official.source_file,
                        "source_row": official.source_row,
                    } if official else None),
                    "review_required": status != "MATCHED",
                    "interpretation": (
                        "Records match by student, academic year, semester, and course code."
                        if status == "MATCHED" else
                        "University result exists but no matching registration was imported. Verify source coverage."
                        if status == "RESULT_WITHOUT_REGISTRATION" else
                        "Registration exists but no matching university result evidence was imported. Verify result publication and source coverage."
                    ),
                })

            totals["matched_course_records"] += matched
            totals["result_without_registration"] += without_registration
            totals["registration_without_result"] += without_result
            result.append({
                "student_id": student.student_id,
                "matched_course_records": matched,
                "result_without_registration": without_registration,
                "registration_without_result": without_result,
                "courses": course_rows,
            })

        return {
            "filters": {
                "academic_year": academic_year,
                "semester": semester,
                "category": category,
                "specialization": specialization,
                "search": search,
            },
            "summary": totals,
            "pagination": {
                "page": page,
                "page_size": page_size,
                "total": total,
                "pages": (total + page_size - 1) // page_size,
            },
            "students": result,
            "data_note": (
                "This is a source reconciliation report only. A mismatch does not establish "
                "a backlog, detention, missing curriculum requirement, or eligibility decision. "
                "Only imported records are compared; absent source data is not treated as a failure."
            ),
        }
    finally:
        db.close()
