import json
from typing import Optional
from fastapi import APIRouter,Depends,HTTPException
from pydantic import BaseModel,Field
from app.database import SessionLocal
from app.models.user import User
from app.models.academic_course import AcademicCourse
from app.models.academic_audit_log import AcademicAuditLog
from app.utils.auth_utils import require_role

router=APIRouter(prefix="/hod/academics/courses",tags=["HOD Course Catalogue"])


def normalize_course_code(value: str) -> str:
    return value.strip().upper()


def normalize_course_text_fields(payload):
    for field in ("course_name", "course_category", "course_type", "applicable_semester", "curriculum_version", "prerequisites"):
        if payload.get(field) is not None:
            payload[field] = payload[field].strip()
    if "course_name" in payload and not payload["course_name"]:
        raise HTTPException(status_code=422, detail="Course name cannot be blank.")
    return payload

class CourseCreate(BaseModel):
    course_code:str=Field(min_length=1,max_length=40)
    course_name:str=Field(min_length=1,max_length=240)
    course_category:Optional[str]=None
    course_type:Optional[str]=None
    applicable_semester:Optional[str]=None
    regular_credits:Optional[int]=Field(default=None,ge=0,le=100)
    honors_credits:Optional[int]=Field(default=None,ge=0,le=100)
    prerequisites:Optional[str]=None
    curriculum_version:Optional[str]=None
    reason:str=Field(min_length=8,max_length=500)

class CourseUpdate(BaseModel):
    course_name:Optional[str]=Field(default=None,min_length=1,max_length=240)
    course_category:Optional[str]=None
    course_type:Optional[str]=None
    applicable_semester:Optional[str]=None
    regular_credits:Optional[int]=Field(default=None,ge=0,le=100)
    honors_credits:Optional[int]=Field(default=None,ge=0,le=100)
    prerequisites:Optional[str]=None
    curriculum_version:Optional[str]=None
    reason:str=Field(min_length=8,max_length=500)

def snapshot(course):
    return {k:getattr(course,k) for k in ["course_code","course_name","course_category","course_type","applicable_semester","regular_credits","honors_credits","prerequisites","curriculum_version","is_active"]}

@router.get("")
def list_courses(search:Optional[str]=None,include_archived:bool=False,actor=Depends(require_role("hod"))):
    db=SessionLocal()
    try:
        q=db.query(AcademicCourse)
        if not include_archived:q=q.filter(AcademicCourse.is_active.is_(True))
        if search:
            term="%"+search.strip()+"%"
            q=q.filter((AcademicCourse.course_code.ilike(term))|(AcademicCourse.course_name.ilike(term)))
        rows=q.order_by(AcademicCourse.course_code).limit(200).all()
        return {"courses":[snapshot(c)|{"id":c.id} for c in rows]}
    finally:db.close()

@router.post("")
def create_course(data:CourseCreate,actor=Depends(require_role("hod"))):
    db=SessionLocal()
    try:
        normalized_code = normalize_course_code(data.course_code)
        if db.query(AcademicCourse).filter(AcademicCourse.course_code == normalized_code).first():
            raise HTTPException(status_code=409, detail="Course code already exists.")
        user = db.query(User).filter(User.user_id == actor["user_id"]).first()
        if not user:
            raise HTTPException(status_code=401, detail="HOD account not found.")
        payload = data.model_dump(exclude={"reason"})
        payload["course_code"] = normalized_code
        payload = normalize_course_text_fields(payload)
        course=AcademicCourse(**payload,is_active=True)
        db.add(course);db.flush()
        db.add(AcademicAuditLog(actor_user_id=user.id,action="CREATE",entity_type="COURSE",entity_id=course.id,
            reason=data.reason.strip(),before_json=None,after_json=json.dumps(snapshot(course))))
        db.commit()
        return {"course":snapshot(course)|{"id":course.id},"audit_recorded":True}
    finally:db.close()

@router.patch("/{course_id}")
def update_course(course_id:int,data:CourseUpdate,actor=Depends(require_role("hod"))):
    db=SessionLocal()
    try:
        course=db.query(AcademicCourse).filter(AcademicCourse.id==course_id).first()
        if not course:raise HTTPException(status_code=404,detail="Course not found.")
        before=snapshot(course);changes=data.model_dump(exclude_unset=True,exclude={"reason"})
        if not changes:raise HTTPException(status_code=400,detail="No course fields supplied.")
        if "course_name" in changes and changes["course_name"] is None:
            raise HTTPException(status_code=422, detail="Course name cannot be null.")
        changes = normalize_course_text_fields(changes)
        for key,value in changes.items():setattr(course,key,value)
        user=db.query(User).filter(User.user_id==actor["user_id"]).first()
        if not user:raise HTTPException(status_code=401,detail="HOD account not found.")
        db.add(AcademicAuditLog(actor_user_id=user.id,action="UPDATE",entity_type="COURSE",entity_id=course.id,
            reason=data.reason.strip(),before_json=json.dumps(before),after_json=json.dumps(snapshot(course))))
        db.commit()
        return {"course":snapshot(course)|{"id":course.id},"audit_recorded":True}
    finally:db.close()

@router.post("/{course_id}/archive")
def archive_course(course_id:int,reason:str,actor=Depends(require_role("hod"))):
    if len(reason.strip())<8:raise HTTPException(status_code=422,detail="Provide a clear archive reason.")
    db=SessionLocal()
    try:
        course=db.query(AcademicCourse).filter(AcademicCourse.id==course_id).first()
        if not course:raise HTTPException(status_code=404,detail="Course not found.")
        if not course.is_active:return {"course_id":course.id,"status":"ALREADY_ARCHIVED"}
        before=snapshot(course);course.is_active=False
        user=db.query(User).filter(User.user_id==actor["user_id"]).first()
        if not user:raise HTTPException(status_code=401,detail="HOD account not found.")
        db.add(AcademicAuditLog(actor_user_id=user.id,action="ARCHIVE",entity_type="COURSE",entity_id=course.id,
            reason=reason.strip(),before_json=json.dumps(before),after_json=json.dumps(snapshot(course))))
        db.commit()
        return {"course_id":course.id,"status":"ARCHIVED","audit_recorded":True}
    finally:db.close()
