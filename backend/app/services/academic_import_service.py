import hashlib,json
from datetime import datetime
from io import BytesIO,StringIO
from pathlib import Path
import pandas as pd
from app.database import SessionLocal
from app.models.user import User
from app.models.student import Student
from app.models.academic_course import AcademicCourse
from app.models.student_course_registration import StudentCourseRegistration
from app.models.academic_import import AcademicImportBatch,AcademicImportRow
from app.models.student_course_component import StudentCourseComponent

MAX_BYTES=15*1024*1024
REQUIRED={"student_id","course_code","academic_year","semester"}
ALLOWED=REQUIRED|{"course_name","course_category","specialization","applicable_credits","registration_status","component","course_nature","study_year","section"}

def clean(v):
    if pd.isna(v): return ""
    s=str(v).strip()
    return s[:-2] if s.endswith(".0") else s

def preview_registration_import(filename,raw,actor_user_id):
    if not raw: raise ValueError("Uploaded file is empty.")
    if len(raw)>MAX_BYTES: raise ValueError("File exceeds 15 MiB.")
    suffix=Path(filename).suffix.lower()
    if suffix==".csv":
        frame=pd.read_csv(StringIO(raw.decode("utf-8-sig")),dtype=object); sheet="CSV"
    elif suffix in (".xlsx",".xlsm"):
        frame=pd.read_excel(BytesIO(raw),dtype=object); sheet="Sheet1"
    else: raise ValueError("Only CSV and XLSX files are supported.")
    frame.columns=[str(c).strip().lower().replace(" ","_") for c in frame.columns]
    missing=sorted(REQUIRED-set(frame.columns)); unknown=sorted(set(frame.columns)-ALLOWED)
    if missing: raise ValueError("Missing required columns: "+", ".join(missing))
    if unknown: raise ValueError("Unrecognised columns need HOD mapping: "+", ".join(unknown))
    digest=hashlib.sha256(raw).hexdigest()
    db=SessionLocal()
    try:
        uploader=db.query(User).filter(User.user_id==actor_user_id).first()
        if not uploader: raise ValueError("HOD account not found.")
        duplicate=db.query(AcademicImportBatch).filter(
            AcademicImportBatch.source_sha256==digest,
            AcademicImportBatch.import_type=="REGISTRATIONS",
            AcademicImportBatch.status.in_(["PREVIEWED","APPROVED"])
        ).first()
        if duplicate: raise ValueError(f"Duplicate file; batch {duplicate.id} already exists.")
        students={x[0] for x in db.query(Student.student_id).all()}
        courses={x.course_code:x for x in db.query(AcademicCourse).all()}
        prepared=[]; seen=set()
        for idx,source in frame.iterrows():
            d={c:clean(source.get(c)) for c in frame.columns}; errors=[]
            sid,code=d["student_id"],d["course_code"]
            if sid not in students: errors.append("Student ID is missing or not in roster.")
            if code not in courses: errors.append("Course code is missing or not in approved catalogue.")
            key=(sid,code,d["academic_year"],d["semester"])
            component=(d.get("component") or "").upper()
            component_key=key+(component,)
            if component_key in seen: errors.append("Duplicate student-course-period-component row in file.")
            if key in seen and not component: errors.append("Repeated course rows require component values.")
            seen.add(component_key)
            if not d["academic_year"] or not d["semester"]: errors.append("Academic year and semester required.")
            if d.get("applicable_credits"):
                try:
                    n=int(float(d["applicable_credits"]))
                    if n<0 or float(d["applicable_credits"])!=n: raise ValueError()
                    d["applicable_credits"]=n
                except ValueError: errors.append("Applicable credits must be a non-negative whole number.")
            if d.get("registration_status"):
                d["registration_status"]=d["registration_status"].upper()
                if d["registration_status"] not in {"REGISTERED","COMPLETED","CANCELLED","WITHDRAWN"}:
                    errors.append("Unsupported registration status.")
            prepared.append((int(idx)+2,d,errors))
        batch=AcademicImportBatch(import_type="REGISTRATIONS",source_filename=Path(filename).name,
            source_sha256=digest,uploaded_by=uploader.id,status="PREVIEWED",total_rows=len(prepared),
            valid_rows=sum(not e for _,_,e in prepared),invalid_rows=sum(bool(e) for _,_,e in prepared))
        db.add(batch); db.flush()
        for rowno,d,errors in prepared:
            db.add(AcademicImportRow(batch_id=batch.id,source_sheet=sheet,source_row=rowno,
                normalized_data=json.dumps(d,ensure_ascii=False),validation_errors=json.dumps(errors),
                status="VALID" if not errors else "INVALID"))
        db.commit()
        return {"batch_id":batch.id,"filename":batch.source_filename,"sha256":digest,
            "status":batch.status,"total_rows":batch.total_rows,"valid_rows":batch.valid_rows,
            "invalid_rows":batch.invalid_rows,"approval_required":True,
            "truncated_preview":len(prepared)>100,
            "rows":[{"source_row":n,"data":d,"errors":e,"status":"VALID" if not e else "INVALID"}
                    for n,d,e in prepared[:100]]}
    except Exception: db.rollback(); raise
    finally: db.close()

def approve_registration_import(batch_id,actor_user_id):
    db=SessionLocal()
    try:
        approver=db.query(User).filter(User.user_id==actor_user_id).first()
        batch=db.query(AcademicImportBatch).filter(AcademicImportBatch.id==batch_id,
            AcademicImportBatch.import_type=="REGISTRATIONS").with_for_update().first()
        if not batch: raise LookupError("Academic import batch not found.")
        if batch.status!="PREVIEWED": raise ValueError("Only PREVIEWED batches can be approved.")
        if batch.invalid_rows: raise ValueError("Batch has invalid rows. Fix source and preview a new file.")
        rows=db.query(AcademicImportRow).filter(AcademicImportRow.batch_id==batch.id).order_by(AcademicImportRow.source_row).all()
        if len(rows)!=batch.total_rows or any(r.status!="VALID" for r in rows):
            raise ValueError("Staged validation incomplete.")
        grouped={}
        for row in rows:
            d=json.loads(row.normalized_data)
            key=(d['student_id'],d['course_code'],d['academic_year'],d['semester'])
            grouped.setdefault(key,[]).append((row,d))
        for key,group in grouped.items():
            row,d=group[0]
            student=db.query(Student).filter(Student.student_id==d['student_id']).first()
            course=db.query(AcademicCourse).filter(AcademicCourse.course_code==d['course_code'],AcademicCourse.is_active.is_(True)).first()
            if not student or not course: raise ValueError(f'Source row {row.source_row}: student/course changed since preview.')
            existing=db.query(StudentCourseRegistration).filter(StudentCourseRegistration.student_id==student.id,StudentCourseRegistration.course_id==course.id,StudentCourseRegistration.academic_year==d['academic_year'],StudentCourseRegistration.semester==d['semester']).first()
            if existing: raise ValueError(f'Source row {row.source_row}: registration already exists; no import committed.')
            registration=StudentCourseRegistration(student_id=student.id,course_id=course.id,course_code_snapshot=d['course_code'],course_title_snapshot=d.get('course_name') or course.course_name,academic_year=d['academic_year'],semester=d['semester'],course_category=d.get('course_category') or course.course_category,specialization=d.get('specialization') or None,applicable_credits=d.get('applicable_credits') or None,registration_status=d.get('registration_status') or 'REGISTERED',registration_source='academic-import:'+str(batch.id))
            db.add(registration); db.flush()
            for source_row,source_data in group:
                component=(source_data.get('component') or '').upper()
                if component: db.add(StudentCourseComponent(registration_id=registration.id,component=component,source_file=batch.source_filename,source_sheet=source_row.source_sheet,source_row=source_row.source_row))
        batch.status="APPROVED"; batch.approved_by=approver.id if approver else None
        batch.approved_at=datetime.utcnow(); db.commit()
        return {"batch_id":batch.id,"status":batch.status,"imported_rows":batch.total_rows}
    except Exception: db.rollback(); raise
    finally: db.close()
