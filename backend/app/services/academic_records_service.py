"""Read-only academic record aggregation; returns only persisted verified fields."""
from app.models.academic_profile import AcademicProfile
from app.models.student_course_registration import StudentCourseRegistration
from app.models.academic_course import AcademicCourse
from app.models.student_mark import StudentMark
from app.models.official_result_evidence import OfficialResultEvidence
from app.models.backlog_history import BacklogHistory
from app.models.detention_history import DetentionHistory
from app.models.academic_category_history import AcademicCategoryHistory
from app.models.credit_progress import CreditProgress
from app.routes.credit_progress import credit_payload


def build_student_academic_record(db, student):
    profile = db.query(AcademicProfile).filter(
        AcademicProfile.student_id == student.id
    ).first()
    registrations = (
        db.query(StudentCourseRegistration, AcademicCourse)
        .join(AcademicCourse, AcademicCourse.id == StudentCourseRegistration.course_id)
        .filter(StudentCourseRegistration.student_id == student.id)
        .order_by(StudentCourseRegistration.academic_year, StudentCourseRegistration.semester,
                  StudentCourseRegistration.course_code_snapshot)
        .all()
    )
    courses = []
    for registration, course in registrations:
        marks = db.query(StudentMark).filter(
            StudentMark.registration_id == registration.id
        ).order_by(StudentMark.recorded_at).all()
        courses.append({
            "registration_id": registration.id,
            "course_code": registration.course_code_snapshot,
            "course_name": registration.course_title_snapshot or course.course_name,
            "course_category": registration.course_category or course.course_category,
            "academic_year": registration.academic_year,
            "semester": registration.semester,
            "applicable_credits": registration.applicable_credits,
            "registration_status": registration.registration_status,
            "marks": [{
                "assessment_name": mark.assessment_name,
                "marks_obtained": mark.marks_obtained,
                "maximum_marks": mark.maximum_marks,
                "grade": mark.grade,
                "result": mark.result,
            } for mark in marks],
        })

    official_results = db.query(OfficialResultEvidence).filter(
        OfficialResultEvidence.student_id == student.id
    ).order_by(OfficialResultEvidence.academic_year, OfficialResultEvidence.semester,
               OfficialResultEvidence.course_code).all()

    backlogs = db.query(BacklogHistory).filter(
        BacklogHistory.student_id == student.id
    ).order_by(BacklogHistory.created_at.desc()).all()
    detentions = db.query(DetentionHistory).filter(
        DetentionHistory.student_id == student.id
    ).order_by(DetentionHistory.created_at.desc()).all()
    category_history = db.query(AcademicCategoryHistory).filter(
        AcademicCategoryHistory.student_id == student.id
    ).order_by(AcademicCategoryHistory.changed_at.asc()).all()
    credits = db.query(CreditProgress).filter(
        CreditProgress.student_id == student.id
    ).first()

    return {
        "student_id": student.student_id,
        "department": student.department,
        "study_year": student.year,
        "programme": profile.programme if profile else None,
        "current_semester": profile.current_semester if profile else None,
        "section": profile.section if profile else None,
        "specialization": profile.specialization if profile else None,
        "original_admission_category": profile.original_admission_category if profile else None,
        "current_academic_category": profile.current_academic_category if profile else None,
        "cgpa": profile.cgpa if profile else None,
        "academic_status": profile.academic_status if profile else None,
        "credits": credit_payload(credits),
        "registered_courses": courses,
        "official_result_evidence": [{
            "academic_year": row.academic_year,
            "semester": row.semester,
            "course_code": row.course_code,
            "raw_result_cell": row.raw_result_cell,
            "grade": row.parsed_grade,
            "earned_credits": row.parsed_earned_credits,
            "course_classification": row.raw_course_classification,
            "attempt_credits": row.attempt_credits,
            "obtained_credits_total": row.obtained_credits_total,
            "source_file": row.source_file,
            "source_sheet": row.source_sheet,
            "source_row": row.source_row,
            "imported_at": row.imported_at.isoformat() if row.imported_at else None,
        } for row in official_results],
        "backlog_history": [{
            "course_code": row.course_code,
            "course_name": row.course_name,
            "original_semester": row.original_semester,
            "status": row.status,
            "verified": row.is_verified,
            "created_at": row.created_at.isoformat() if row.created_at else None,
            "cleared_at": row.cleared_at.isoformat() if row.cleared_at else None,
        } for row in backlogs],
        "detention_history": [{
            "academic_year": row.academic_year,
            "semester": row.semester,
            "reason": row.reason,
            "status": row.status,
            "verified": row.is_verified,
            "created_at": row.created_at.isoformat() if row.created_at else None,
        } for row in detentions],
        "academic_category_history": [{
            "previous_category": row.previous_category,
            "new_category": row.new_category,
            "reason": row.reason,
            "triggering_event_type": row.triggering_event_type,
            "triggering_event_id": row.triggering_event_id,
            "changed_at": row.changed_at.isoformat() if row.changed_at else None,
        } for row in category_history],
        "data_completeness": {
            "profile_available": profile is not None,
            "registered_course_count": len(courses),
            "marks_available": any(course["marks"] for course in courses),
            "note": "Only imported or verified records are returned. Missing values are not estimated."
        }
    }
