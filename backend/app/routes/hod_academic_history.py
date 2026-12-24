"""HOD-controlled backlog and detention history with audited verification."""
import json
from typing import Optional
from fastapi import APIRouter,Depends,HTTPException
from pydantic import BaseModel,Field
from app.database import SessionLocal
from app.models.user import User
from app.models.student import Student
from app.models.backlog_history import BacklogHistory
from app.models.detention_history import DetentionHistory
from app.models.academic_audit_log import AcademicAuditLog
from app.services.academic_category_service import apply_permanent_honors_conversion
from app.utils.auth_utils import require_role

router=APIRouter(prefix="/hod/academics/history",tags=["HOD Backlog and Detention History"])

class BacklogCreate(BaseModel):
    student_id:str=Field(min_length=1,max_length=80)
    course_code:str=Field(min_length=1,max_length=50)
    course_name:Optional[str]=Field(default=None,max_length=240)
    original_semester:Optional[str]=None
    status:str=Field(default="ACTIVE",max_length=30)
    source_reference:Optional[str]=None
    notes:Optional[str]=None
    reason:str=Field(min_length=8,max_length=500)

class DetentionCreate(BaseModel):
    student_id:str=Field(min_length=1,max_length=80)
    academic_year:Optional[str]=None
    semester:Optional[str]=None
    reason_detail:Optional[str]=None
    status:str=Field(default="RECORDED",max_length=30)
    source_reference:Optional[str]=None
    notes:Optional[str]=None
    reason:str=Field(min_length=8,max_length=500)

def actor_user(db,actor):
    user=db.query(User).filter(User.user_id==actor["user_id"]).first()
    if not user:raise HTTPException(status_code=401,detail="Account not found.")
    return user

def get_iot_student(db,registration):
    student=db.query(Student).filter(Student.student_id==registration).first()
    if not student or student.department not in ("IoT","Internet of Things"):
        raise HTTPException(status_code=404,detail="IoT student not found.")
    return student

@router.get("/{student_id}")
def history(student_id:str,actor=Depends(require_role("hod"))):
    db=SessionLocal()
    try:
        student=get_iot_student(db,student_id)
        backlogs=db.query(BacklogHistory).filter(BacklogHistory.student_id==student.id).order_by(BacklogHistory.created_at.desc()).all()
        detentions=db.query(DetentionHistory).filter(DetentionHistory.student_id==student.id).order_by(DetentionHistory.created_at.desc()).all()
        return {"student_id":student.student_id,
            "backlogs":[{"id":r.id,"course_code":r.course_code,"course_name":r.course_name,"semester":r.original_semester,"status":r.status,"verified":r.is_verified,"created_at":r.created_at.isoformat() if r.created_at else None,"cleared_at":r.cleared_at.isoformat() if r.cleared_at else None,"source_reference":r.source_reference,"notes":r.notes} for r in backlogs],
            "detentions":[{"id":r.id,"academic_year":r.academic_year,"semester":r.semester,"reason":r.reason,"status":r.status,"verified":r.is_verified,"created_at":r.created_at.isoformat() if r.created_at else None,"source_reference":r.source_reference,"notes":r.notes} for r in detentions]}
    finally:db.close()

@router.post("/backlogs")
def create_backlog(data:BacklogCreate,actor=Depends(require_role("hod"))):
    if data.status.strip().upper() != "ACTIVE":
        raise HTTPException(status_code=422,detail="New backlog records must start as ACTIVE. Use the audited clear action to mark them CLEARED.")
    db=SessionLocal()
    try:
        student=get_iot_student(db,data.student_id);user=actor_user(db,actor)
        row=BacklogHistory(student_id=student.id,course_code=data.course_code.strip().upper(),course_name=data.course_name,
            original_semester=data.original_semester,status=data.status.upper(),is_verified=False,
            source_reference=data.source_reference,notes=data.notes)
        db.add(row);db.flush()
        db.add(AcademicAuditLog(actor_user_id=user.id,action="CREATE_UNVERIFIED",entity_type="BACKLOG",entity_id=row.id,
            reason=data.reason,before_json=None,after_json=json.dumps({"student_id":student.student_id,"course_code":row.course_code,"status":row.status,"verified":False})))
        db.commit()
        return {"id":row.id,"status":row.status,"verified":False,"conversion_applied":False}
    except Exception:db.rollback();raise
    finally:db.close()

@router.post("/detentions")
def create_detention(data:DetentionCreate,actor=Depends(require_role("hod"))):
    if data.status.strip().upper() != "RECORDED":
        raise HTTPException(status_code=422,detail="New detention records must start as RECORDED.")
    db=SessionLocal()
    try:
        student=get_iot_student(db,data.student_id);user=actor_user(db,actor)
        row=DetentionHistory(student_id=student.id,academic_year=data.academic_year,semester=data.semester,
            reason=data.reason_detail,status=data.status.upper(),is_verified=False,source_reference=data.source_reference,notes=data.notes)
        db.add(row);db.flush()
        db.add(AcademicAuditLog(actor_user_id=user.id,action="CREATE_UNVERIFIED",entity_type="DETENTION",entity_id=row.id,
            reason=data.reason,before_json=None,after_json=json.dumps({"student_id":student.student_id,"status":row.status,"verified":False})))
        db.commit()
        return {"id":row.id,"status":row.status,"verified":False,"conversion_applied":False}
    except Exception:db.rollback();raise
    finally:db.close()

@router.post("/backlogs/{event_id}/clear")
def clear_backlog(event_id:int,reason:str,actor=Depends(require_role("hod"))):
    if len(reason.strip())<8:
        raise HTTPException(status_code=422,detail="Provide a reason for clearing the backlog.")
    db=SessionLocal()
    try:
        user=actor_user(db,actor)
        row=db.query(BacklogHistory).filter(BacklogHistory.id==event_id).first()
        if not row:
            raise HTTPException(status_code=404,detail="Backlog record not found.")
        student=db.query(Student).filter(Student.id==row.student_id).first()
        if not student or student.department not in ("IoT","Internet of Things"):
            raise HTTPException(status_code=404,detail="IoT student not found.")
        if not row.is_verified:
            raise HTTPException(status_code=409,detail="Verify the backlog record before clearing it.")
        if row.status.upper()=="CLEARED" or row.cleared_at is not None:
            return {"id":row.id,"status":"CLEARED","already_cleared":True}
        from datetime import datetime
        before={"status":row.status,"cleared_at":None}
        row.status="CLEARED"
        row.cleared_at=datetime.utcnow()
        db.add(AcademicAuditLog(actor_user_id=user.id,action="CLEAR",entity_type="BACKLOG",entity_id=row.id,
            reason=reason.strip(),before_json=json.dumps(before),after_json=json.dumps({"status":row.status,"cleared_at":row.cleared_at.isoformat()})))
        db.commit()
        return {"id":row.id,"status":"CLEARED","already_cleared":False}
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


@router.post("/{event_type}/{event_id}/verify")
def verify_event(event_type:str,event_id:int,reason:str,actor=Depends(require_role("hod"))):
    if event_type.lower() not in ("backlog","detention"):
        raise HTTPException(status_code=404,detail="Unsupported history type.")
    if len(reason.strip())<8:raise HTTPException(status_code=422,detail="Provide a verification reason.")
    db=SessionLocal()
    try:
        user=actor_user(db,actor);kind=event_type.upper()
        model=BacklogHistory if kind=="BACKLOG" else DetentionHistory
        row=db.query(model).filter(model.id==event_id).first()
        if not row:raise HTTPException(status_code=404,detail="Academic history event not found.")
        student=db.query(Student).filter(Student.id==row.student_id).first()
        if not student or student.department not in ("IoT","Internet of Things"):
            raise HTTPException(status_code=404,detail="IoT student not found.")
        was_verified = row.is_verified
        before={"verified":was_verified,"status":row.status}
        # Re-run conversion for previously verified events too. This repairs
        # records verified before category conversion was wired into this route.
        row.is_verified=True
        converted=apply_permanent_honors_conversion(db,student.id,kind,row.id,changed_by=user.id)
        if not was_verified or converted:
            after={"verified":True,"status":row.status,"conversion_applied":converted}
            action = "VERIFY" if not was_verified else "RECONCILE_VERIFICATION"
            db.add(AcademicAuditLog(actor_user_id=user.id,action=action,entity_type=kind,entity_id=row.id,
                reason=reason.strip(),before_json=json.dumps(before),after_json=json.dumps(after)))
        db.commit()
        return {"id":row.id,"verified":True,"conversion_applied":converted,"status":"ALREADY_VERIFIED" if was_verified else "VERIFIED","current_category":"REGULAR" if converted else None}
    except Exception:db.rollback();raise
    finally:db.close()
