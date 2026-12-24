"""HOD academic overview and student marks register (read-only)."""
from typing import Optional
from fastapi import APIRouter,Depends,Query
from sqlalchemy import or_
from app.database import SessionLocal
from app.models.student import Student
from app.models.user import User
from app.models.academic_profile import AcademicProfile
from app.models.student_course_registration import StudentCourseRegistration
from app.models.academic_course import AcademicCourse
from app.models.student_mark import StudentMark
from app.models.official_result_evidence import OfficialResultEvidence
from app.models.backlog_history import BacklogHistory
from app.models.detention_history import DetentionHistory
from app.models.credit_progress import CreditProgress
from app.routes.credit_progress import credit_payload
from app.utils.auth_utils import require_role

router=APIRouter(prefix="/hod/academics",tags=["HOD Academic Overview"])

def iot_students(db):
    return db.query(Student).filter(Student.department.in_(["IoT","Internet of Things"]))

@router.get("/dashboard")
def academic_dashboard(
    academic_year:Optional[str]=None,
    semester:Optional[str]=None,
    category:Optional[str]=None,
    specialization:Optional[str]=None,
    search:Optional[str]=None,
    page:int=Query(1,ge=1),
    page_size:int=Query(25,ge=1,le=100),
    actor=Depends(require_role("hod"))
):
    db=SessionLocal()
    try:
        q=iot_students(db).outerjoin(AcademicProfile,AcademicProfile.student_id==Student.id)
        if category:q=q.filter(AcademicProfile.current_academic_category==category.upper())
        if specialization:q=q.filter(AcademicProfile.specialization==specialization)
        if search:
            term="%"+search.strip()+"%"
            q=q.outerjoin(User,User.id==Student.user_id).filter(or_(Student.student_id.ilike(term),User.name.ilike(term)))
        total=q.count()
        # Filter choices must describe the complete filtered cohort, not only
        # the current pagination page, otherwise options disappear on page 2+.
        cohort_ids=q.with_entities(Student.id).distinct().subquery()
        categories={value for (value,) in db.query(AcademicProfile.current_academic_category)
            .filter(AcademicProfile.student_id.in_(cohort_ids),
                AcademicProfile.current_academic_category.isnot(None)).distinct().all()}
        specializations={value for (value,) in db.query(AcademicProfile.specialization)
            .filter(AcademicProfile.student_id.in_(cohort_ids),
                AcademicProfile.specialization.isnot(None)).distinct().all()}
        filter_years={value for (value,) in db.query(StudentCourseRegistration.academic_year)
            .filter(StudentCourseRegistration.student_id.in_(cohort_ids),
                StudentCourseRegistration.academic_year.isnot(None)).distinct().all()}
        filter_semesters={value for (value,) in db.query(StudentCourseRegistration.semester)
            .filter(StudentCourseRegistration.student_id.in_(cohort_ids),
                StudentCourseRegistration.semester.isnot(None)).distinct().all()}
        students=q.order_by(Student.student_id).offset((page-1)*page_size).limit(page_size).all()
        student_rows=[]
        totals={"registered_students":total,"registrations":0,"marks_recorded":0,"official_result_evidence_rows":0,"active_backlogs":0,"verified_detentions":0}
        for student in students:
            profile=db.query(AcademicProfile).filter(AcademicProfile.student_id==student.id).first()
            regq=db.query(StudentCourseRegistration,AcademicCourse).join(
                AcademicCourse,AcademicCourse.id==StudentCourseRegistration.course_id
            ).filter(StudentCourseRegistration.student_id==student.id)
            if academic_year:regq=regq.filter(StudentCourseRegistration.academic_year==academic_year)
            if semester:regq=regq.filter(StudentCourseRegistration.semester==semester)
            regs=regq.order_by(StudentCourseRegistration.academic_year,StudentCourseRegistration.semester,StudentCourseRegistration.course_code_snapshot).all()
            course_rows=[];marks_count=0
            for reg,course in regs:
                marks=db.query(StudentMark).filter(StudentMark.registration_id==reg.id).order_by(StudentMark.recorded_at).all()
                marks_count+=len(marks)
                course_rows.append({
                    "registration_id":reg.id,"course_code":reg.course_code_snapshot,
                    "course_name":reg.course_title_snapshot or course.course_name,
                    "course_category":reg.course_category or course.course_category,
                    "academic_year":reg.academic_year,"semester":reg.semester,
                    "credits":reg.applicable_credits,"registration_status":reg.registration_status,
                    "marks":[{"assessment":m.assessment_name,"obtained":m.marks_obtained,
                        "maximum":m.maximum_marks,"grade":m.grade,"result":m.result} for m in marks]
                })
            evidence_query=db.query(OfficialResultEvidence).filter(OfficialResultEvidence.student_id==student.id)
            if academic_year:evidence_query=evidence_query.filter(OfficialResultEvidence.academic_year==academic_year)
            if semester:evidence_query=evidence_query.filter(OfficialResultEvidence.semester==semester)
            official_evidence=evidence_query.order_by(OfficialResultEvidence.academic_year,OfficialResultEvidence.semester,OfficialResultEvidence.course_code).all()
            backlog_count=db.query(BacklogHistory).filter(BacklogHistory.student_id==student.id,
                BacklogHistory.status=="ACTIVE").count()
            detention_count=db.query(DetentionHistory).filter(DetentionHistory.student_id==student.id,
                DetentionHistory.is_verified.is_(True)).count()
            credits=db.query(CreditProgress).filter(CreditProgress.student_id==student.id).first()
            user=db.query(User).filter(User.id==student.user_id).first()
            student_rows.append({
                "student_id":student.student_id,"name":user.name if user else None,
                "study_year":student.year,"programme":profile.programme if profile else None,
                "semester":profile.current_semester if profile else None,"section":profile.section if profile else None,
                "specialization":profile.specialization if profile else None,
                "original_category":profile.original_admission_category if profile else None,
                "current_category":profile.current_academic_category if profile else None,
                "cgpa":profile.cgpa if profile else None,"academic_status":profile.academic_status if profile else None,
                "credit_progress":credit_payload(credits),"registered_course_count":len(course_rows),
                "marks_count":marks_count,"official_result_evidence_count":len(official_evidence),
                "official_result_evidence":[{"academic_year":r.academic_year,"semester":r.semester,
                    "course_code":r.course_code,"raw_result_cell":r.raw_result_cell,
                    "grade_as_reported":r.parsed_grade,"earned_credits_as_reported":r.parsed_earned_credits,
                    "course_classification_as_reported":r.raw_course_classification,
                    "attempt_credits_total":r.attempt_credits,"obtained_credits_total":r.obtained_credits_total,
                    "source_file":r.source_file,"source_row":r.source_row} for r in official_evidence],
                "active_backlog_count":backlog_count,
                "verified_detention_count":detention_count,"courses":course_rows
            })
            totals["registrations"]+=len(course_rows);totals["marks_recorded"]+=marks_count;totals["official_result_evidence_rows"]+=len(official_evidence)
            totals["active_backlogs"]+=backlog_count;totals["verified_detentions"]+=detention_count
        return {"filters":{"academic_year":academic_year,"semester":semester,"category":category,
                "specialization":specialization,"search":search,
                "available_academic_years":sorted(filter_years),"available_semesters":sorted(filter_semesters),
                "available_categories":sorted(categories),"available_specializations":sorted(specializations)},
            "summary":totals,"pagination":{"page":page,"page_size":page_size,"total":total,
                "pages":(total+page_size-1)//page_size},"students":student_rows,
            "data_note":"Only persisted academic profiles, registrations, marks and verified history are shown. Missing values are not inferred."}
    finally:db.close()
