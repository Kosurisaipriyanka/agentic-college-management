import json
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models.student import Student
from app.models.user import User
from app.models.counsellor import Counsellor
from app.models.parent import Parent
from app.models.parent_student_link import ParentStudentLink
from app.models.message import Message
from app.models.agent_message_draft import AgentMessageDraft
from app.models.student_counsellor_assignment import StudentCounsellorAssignment
from app.agents.attendance_agent import build_attendance_summary, draft_parent_message
from app.agents.orchestrator_agent import orchestrate_student_question
from app.agents.student_risk_agent import assess_student_risk
from app.agents.department_reporting_agent import build_department_report
from app.agents.course_tutor_agent import build_course_learning_guidance
from app.utils.auth_utils import get_current_user

router = APIRouter(prefix="/agent", tags=["Agentic Attendance Workflow"])


class ReviewRequest(BaseModel):
    note: str = Field(default="", max_length=1000)


class StudentSupportQuestion(BaseModel):
    registration_number: str = Field(min_length=1, max_length=50)
    question: str = Field(min_length=1, max_length=500)


class CourseTutorQuestion(BaseModel):
    registration_number: str = Field(min_length=1, max_length=50)
    question: str = Field(min_length=1, max_length=500)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def authorized_student(db: Session, registration_number: str, actor: dict):
    student = db.query(Student).filter(Student.student_id == registration_number).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")
    roles = set(actor.get("roles") or [actor["role"]])
    role, uid = actor["role"], actor["user_id"]
    if "hod" in roles:
        if (student.department or "").strip().lower() in {"iot", "internet of things"}:
            return student
        raise HTTPException(status_code=403, detail="Only IoT student records are available")
    actor_user = db.query(User).filter(User.user_id == uid).first()
    if "student" in roles and actor_user and student.user_id == actor_user.id:
        return student
    if "parent" in roles and actor_user:
        parent = db.query(Parent).filter(Parent.user_id == actor_user.id).first()
        if parent:
            if parent.student_id == student.id:
                return student
            linked = db.query(ParentStudentLink).filter(
                ParentStudentLink.parent_id == parent.id,
                ParentStudentLink.student_id == student.id
            ).first()
            if linked:
                return student
    if "counsellor" in roles and actor_user:
        counsellor = db.query(Counsellor).filter(Counsellor.user_id == actor_user.id).first()
        if counsellor:
            assignment = db.query(StudentCounsellorAssignment).filter(
                StudentCounsellorAssignment.student_id == student.id,
                StudentCounsellorAssignment.counsellor_id == counsellor.id
            ).first()
            if assignment:
                return student
    raise HTTPException(status_code=403, detail="Access denied")




def require_hod_actor(actor: dict):
    roles = set(actor.get("roles") or [actor.get("role")])
    if "hod" not in roles:
        raise HTTPException(status_code=403, detail="Only HOD can access this department view")
    return actor

def require_staff_for_student(db: Session, student: Student, actor: dict):
    roles = set(actor.get("roles") or [actor["role"]])
    if not roles.intersection({"hod", "counsellor"}):
        raise HTTPException(status_code=403, detail="Only HOD or counsellor can review parent-message drafts")
    authorized_student(db, student.student_id, actor)
    reviewer = db.query(User).filter(User.user_id == actor["user_id"]).first()
    if not reviewer:
        raise HTTPException(status_code=401, detail="Reviewer account not found")
    return reviewer


@router.get("/attendance/{registration_number}")
def attendance_summary(registration_number: str, actor=Depends(get_current_user), db: Session = Depends(get_db)):
    student = authorized_student(db, registration_number, actor)
    return build_attendance_summary(db, student)


@router.post("/attendance/{registration_number}/draft-parent-message")
def draft_message(registration_number: str, actor=Depends(get_current_user), db: Session = Depends(get_db)):
    roles = set(actor.get("roles") or [actor["role"]])
    if not roles.intersection({"hod", "counsellor"}):
        raise HTTPException(status_code=403, detail="Only HOD or counsellor can draft parent messages")
    student = authorized_student(db, registration_number, actor)
    summary = build_attendance_summary(db, student)
    draft = draft_parent_message(summary)
    creator = db.query(User).filter(User.user_id == actor["user_id"]).first()
    if not creator:
        raise HTTPException(status_code=401, detail="Account not found")
    record = AgentMessageDraft(
        student_id=student.id,
        created_by=creator.id,
        draft_text=draft["draft"],
        verified_summary=json.dumps(summary, ensure_ascii=False),
        status="PENDING"
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return {
        "draft_id": record.id,
        "student_id": student.student_id,
        "verified_summary": summary,
        "message_draft": record.draft_text,
        "draft_source": draft["source"],
        "status": record.status,
        "approval_required": True,
        "send_automatically": False,
        "note": "This message has not been sent. A HOD or assigned counsellor must approve it."
    }


@router.get("/drafts/pending")
def pending_drafts(actor=Depends(get_current_user), db: Session = Depends(get_db)):
    roles = set(actor.get("roles") or [actor["role"]])
    if not roles.intersection({"hod", "counsellor"}):
        raise HTTPException(status_code=403, detail="Only HOD or counsellor can view pending drafts")
    query = db.query(AgentMessageDraft, Student).join(
        Student, AgentMessageDraft.student_id == Student.id
    ).filter(
        AgentMessageDraft.status == "PENDING",
        Student.department.in_(["IoT", "Internet of Things"])
    ).order_by(AgentMessageDraft.created_at.asc())
    result = []
    for draft, student in query.all():
        try:
            require_staff_for_student(db, student, actor)
        except HTTPException:
            continue
        result.append({
            "draft_id": draft.id,
            "student_id": student.student_id,
            "draft_text": draft.draft_text,
            "verified_summary": json.loads(draft.verified_summary),
            "created_at": draft.created_at.isoformat() if draft.created_at else None
        })
    return {"total": len(result), "drafts": result}


@router.post("/drafts/{draft_id}/approve")
def approve_draft(draft_id: int, data: ReviewRequest, actor=Depends(get_current_user), db: Session = Depends(get_db)):
    draft = db.query(AgentMessageDraft).filter(AgentMessageDraft.id == draft_id).first()
    if not draft:
        raise HTTPException(status_code=404, detail="Draft not found")
    if draft.status != "PENDING":
        raise HTTPException(status_code=409, detail="This draft has already been reviewed")
    student = db.query(Student).filter(Student.id == draft.student_id).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")
    reviewer = require_staff_for_student(db, student, actor)
    parent = db.query(Parent).filter(Parent.student_id == student.id).first()
    if not parent:
        raise HTTPException(status_code=409, detail="No parent account is linked to this student")
    parent_user = db.query(User).filter(User.id == parent.user_id).first()
    if not parent_user:
        raise HTTPException(status_code=409, detail="Linked parent account is unavailable")

    message = Message(
        sender_id=reviewer.id,
        receiver_id=parent_user.id,
        message=draft.draft_text,
        status="SENT"
    )
    try:
        db.add(message)
        db.flush()
        draft.status = "APPROVED"
        draft.reviewed_by = reviewer.id
        draft.reviewed_at = datetime.utcnow()
        draft.review_note = data.note.strip() or None
        draft.sent_message_id = message.id
        db.commit()
        db.refresh(message)
        return {
            "message": "Draft approved and sent to the linked parent",
            "draft_id": draft.id,
            "status": draft.status,
            "sent_message_id": message.id,
            "parent_user_id": parent_user.user_id
        }
    except Exception:
        db.rollback()
        raise HTTPException(status_code=500, detail="Could not approve and send draft")


@router.post("/drafts/{draft_id}/reject")
def reject_draft(draft_id: int, data: ReviewRequest, actor=Depends(get_current_user), db: Session = Depends(get_db)):
    draft = db.query(AgentMessageDraft).filter(AgentMessageDraft.id == draft_id).first()
    if not draft:
        raise HTTPException(status_code=404, detail="Draft not found")
    if draft.status != "PENDING":
        raise HTTPException(status_code=409, detail="This draft has already been reviewed")
    student = db.query(Student).filter(Student.id == draft.student_id).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")
    reviewer = require_staff_for_student(db, student, actor)
    draft.status = "REJECTED"
    draft.reviewed_by = reviewer.id
    draft.reviewed_at = datetime.utcnow()
    draft.review_note = data.note.strip() or None
    db.commit()
    return {"message": "Draft rejected; no message was sent", "draft_id": draft.id, "status": draft.status}



@router.post("/student-support/ask")
def ask_student_support(
    data: StudentSupportQuestion,
    actor=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Answer a student's or authorized stakeholder's question from persisted records."""
    question = data.question.strip()
    if not question:
        raise HTTPException(status_code=422, detail="Question cannot be blank")
    student = authorized_student(db, data.registration_number.strip(), actor)
    result = orchestrate_student_question(db, student, question)
    result["student_id"] = student.student_id
    result["note"] = "Answers use imported or verified records only. Missing values are not estimated."
    return result



@router.get("/risk/overview")
def student_risk_overview(actor=Depends(get_current_user), db: Session = Depends(get_db)):
    """HOD-only overview of explainable attendance, verified backlog and credit signals."""
    require_hod_actor(actor)
    students = db.query(Student).filter(
        Student.department.in_(["IoT", "Internet of Things"])
    ).order_by(Student.student_id).all()
    results = []
    for student in students:
        item = assess_student_risk(db, student)
        user = db.query(User).filter(User.id == student.user_id).first()
        item["student_name"] = user.name if user else None
        item["year"] = student.year
        results.append(item)
    return {
        "department": "Internet of Things",
        "total_students": len(results),
        "students_with_signals": sum(1 for item in results if item["signals"]),
        "students": results,
        "note": "Review signals with source records. This endpoint does not make eligibility, detention, backlog, or other academic decisions.",
    }



@router.get("/reports/department")
def department_report(actor=Depends(get_current_user), db: Session = Depends(get_db)):
    """HOD-only descriptive report from explainable student risk signals."""
    require_hod_actor(actor)
    students = db.query(Student).filter(
        Student.department.in_(["IoT", "Internet of Things"])
    ).order_by(Student.year, Student.student_id).all()
    rows = []
    for student in students:
        item = assess_student_risk(db, student)
        item["year"] = student.year
        rows.append(item)
    report = build_department_report(rows)
    report["department"] = "Internet of Things"
    report["generated_from"] = "persisted academic and attendance records"
    return report



@router.post("/tutor/ask")
def ask_course_tutor(
    data: CourseTutorQuestion,
    actor=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Provide course-specific learning guidance from authorized academic records."""
    question = data.question.strip()
    if not question:
        raise HTTPException(status_code=422, detail="Question cannot be blank")
    student = authorized_student(db, data.registration_number.strip(), actor)
    result = build_course_learning_guidance(db, student, question)
    result["student_id"] = student.student_id
    result["note"] = "Use the official syllabus and faculty guidance. Registration is not course completion; missing marks are not estimated."
    return result
