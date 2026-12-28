import hashlib,json,math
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
from app.models.student_mark import StudentMark

MAX_BYTES=15*1024*1024
REQUIRED={"student_id","course_code","academic_year","semester"}
ALLOWED=REQUIRED|{"course_name","course_category","specialization","applicable_credits","registration_status","component","course_nature","study_year","section"}

def clean(v):
    if pd.isna(v): return ""
    s=str(v).strip()
    return s[:-2] if s.endswith(".0") else s

def validate_mark_values(obtained_value, maximum_value):
    """Parse finite marks and enforce the official 0..maximum range."""
    obtained = float(obtained_value)
    maximum = float(maximum_value)
    if not math.isfinite(obtained) or not math.isfinite(maximum):
        raise ValueError("Marks must be finite numbers.")
    if maximum <= 0 or obtained < 0 or obtained > maximum:
        raise ValueError("Marks must be between zero and a positive maximum.")
    return obtained, maximum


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
    if frame.empty: raise ValueError("The uploaded registration file contains no data rows.")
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
                if component: db.add(StudentCourseComponent(registration_id=registration.id,component=component,source_file=batch.source_filename,source_sheet=source_row.source_sheet,source_row=source_row.source_row,
                    source_data=json.dumps(d, ensure_ascii=False)))
        batch.status="APPROVED"; batch.approved_by=approver.id if approver else None
        batch.approved_at=datetime.utcnow(); db.commit()
        return {"batch_id":batch.id,"status":batch.status,"imported_rows":batch.total_rows}
    except Exception: db.rollback(); raise
    finally: db.close()


MARK_REQUIRED={"student_id","course_code","academic_year","semester","assessment_name","marks_obtained","maximum_marks"}
MARK_ALLOWED=MARK_REQUIRED|{"grade","result"}

def preview_marks_import(filename,raw,actor_user_id):
    if not raw: raise ValueError("Uploaded file is empty.")
    if len(raw)>MAX_BYTES: raise ValueError("File exceeds 15 MiB.")
    suffix=Path(filename).suffix.lower()
    if suffix==".csv":
        frame=pd.read_csv(StringIO(raw.decode("utf-8-sig")),dtype=object); sheet="CSV"
    elif suffix in (".xlsx",".xlsm"):
        frame=pd.read_excel(BytesIO(raw),dtype=object); sheet="Sheet1"
    else: raise ValueError("Only CSV and XLSX files are supported.")
    frame.columns=[str(c).strip().lower().replace(" ","_") for c in frame.columns]
    missing=sorted(MARK_REQUIRED-set(frame.columns)); unknown=sorted(set(frame.columns)-MARK_ALLOWED)
    if missing: raise ValueError("Missing required columns: "+", ".join(missing))
    if unknown: raise ValueError("Unrecognised columns: "+", ".join(unknown))
    if frame.empty: raise ValueError("The uploaded marks file contains no data rows.")
    digest=hashlib.sha256(raw).hexdigest()
    db=SessionLocal()
    try:
        uploader=db.query(User).filter(User.user_id==actor_user_id).first()
        if not uploader: raise ValueError("HOD account not found.")
        duplicate=db.query(AcademicImportBatch).filter(AcademicImportBatch.source_sha256==digest,
            AcademicImportBatch.import_type=="MARKS",AcademicImportBatch.status.in_(["PREVIEWED","APPROVED"])).first()
        if duplicate: raise ValueError(f"Duplicate file; batch {duplicate.id} already exists.")
        prepared=[]; seen=set()
        for idx,source in frame.iterrows():
            d={c:clean(source.get(c)) for c in frame.columns}; errors=[]
            student=db.query(Student).filter(Student.student_id==d["student_id"]).first() if d["student_id"] else None
            course=db.query(AcademicCourse).filter(AcademicCourse.course_code==d["course_code"]).first() if d["course_code"] else None
            if not student: errors.append("Student ID is missing or not in roster.")
            if not course: errors.append("Course code is missing or not in catalogue.")
            registration=None
            if student and course and d["academic_year"] and d["semester"]:
                registration=db.query(StudentCourseRegistration).filter(
                    StudentCourseRegistration.student_id==student.id,StudentCourseRegistration.course_id==course.id,
                    StudentCourseRegistration.academic_year==d["academic_year"],StudentCourseRegistration.semester==d["semester"]).first()
                if not registration: errors.append("No matching student course registration exists.")
            if not d["assessment_name"]: errors.append("Assessment name is required.")
            try:
                obtained, maximum = validate_mark_values(d["marks_obtained"], d["maximum_marks"])
                d["marks_obtained"]=obtained; d["maximum_marks"]=maximum
            except (ValueError,TypeError):
                errors.append("Marks must be numeric; maximum must be positive and obtained marks must be between zero and maximum.")
            key=(d["student_id"],d["course_code"],d["academic_year"],d["semester"],d["assessment_name"])
            if key in seen: errors.append("Duplicate student-course-assessment row in file.")
            seen.add(key)
            if registration and d["assessment_name"]:
                exists=db.query(StudentMark).filter(StudentMark.registration_id==registration.id,
                    StudentMark.assessment_name==d["assessment_name"]).first()
                if exists: errors.append("Assessment already has a recorded mark; use an approved correction workflow.")
            prepared.append((int(idx)+2,d,errors))
        batch=AcademicImportBatch(import_type="MARKS",source_filename=Path(filename).name,
            source_sha256=digest,uploaded_by=uploader.id,status="PREVIEWED",total_rows=len(prepared),
            valid_rows=sum(not e for _,_,e in prepared),invalid_rows=sum(bool(e) for _,_,e in prepared))
        db.add(batch); db.flush()
        for rowno,d,errors in prepared:
            db.add(AcademicImportRow(batch_id=batch.id,source_sheet=sheet,source_row=rowno,
                normalized_data=json.dumps(d,ensure_ascii=False),validation_errors=json.dumps(errors),
                status="VALID" if not errors else "INVALID"))
        db.commit()
        return {"batch_id":batch.id,"filename":batch.source_filename,"status":batch.status,
            "total_rows":batch.total_rows,"valid_rows":batch.valid_rows,"invalid_rows":batch.invalid_rows,
            "approval_required":True,"truncated_preview":len(prepared)>100,
            "rows":[{"source_row":n,"data":d,"errors":e,"status":"VALID" if not e else "INVALID"} for n,d,e in prepared[:100]]}
    except Exception: db.rollback(); raise
    finally: db.close()

def approve_marks_import(batch_id,actor_user_id):
    db=SessionLocal()
    try:
        approver=db.query(User).filter(User.user_id==actor_user_id).first()
        batch=db.query(AcademicImportBatch).filter(AcademicImportBatch.id==batch_id,
            AcademicImportBatch.import_type=="MARKS").with_for_update().first()
        if not batch: raise LookupError("Marks import batch not found.")
        if batch.status!="PREVIEWED": raise ValueError("Only PREVIEWED batches can be approved.")
        if batch.invalid_rows: raise ValueError("Batch has invalid rows. Correct the source and upload a new preview.")
        rows=db.query(AcademicImportRow).filter(AcademicImportRow.batch_id==batch.id).order_by(AcademicImportRow.source_row).all()
        if len(rows)!=batch.total_rows or any(r.status!="VALID" for r in rows):
            raise ValueError("Staged validation incomplete.")
        for row in rows:
            d=json.loads(row.normalized_data)
            student=db.query(Student).filter(Student.student_id==d["student_id"]).first()
            course=db.query(AcademicCourse).filter(AcademicCourse.course_code==d["course_code"]).first()
            registration=db.query(StudentCourseRegistration).filter(
                StudentCourseRegistration.student_id==student.id,StudentCourseRegistration.course_id==course.id,
                StudentCourseRegistration.academic_year==d["academic_year"],StudentCourseRegistration.semester==d["semester"]).first()
            if not registration: raise ValueError(f"Source row {row.source_row}: registration changed since preview.")
            if db.query(StudentMark).filter(StudentMark.registration_id==registration.id,
                StudentMark.assessment_name==d["assessment_name"]).first():
                raise ValueError(f"Source row {row.source_row}: assessment mark already exists. No rows committed.")
            db.add(StudentMark(registration_id=registration.id,assessment_name=d["assessment_name"],
                marks_obtained=d["marks_obtained"],maximum_marks=d["maximum_marks"],
                grade=d.get("grade") or None,result=d.get("result") or None))
        batch.status="APPROVED";batch.approved_by=approver.id if approver else None;batch.approved_at=datetime.utcnow()
        db.commit()
        return {"batch_id":batch.id,"status":batch.status,"imported_rows":batch.total_rows}
    except Exception: db.rollback(); raise
    finally: db.close()


SRC_REQUIRED = {"university_id", "coursecode", "ltps", "academicyear", "semester"}
SRC_ALIASES = {
    "university_id": "student_id", "coursecode": "course_code",
    "coursedesc": "course_name", "ltps": "component",
    "academicyear": "academic_year", "semester": "semester",
    "bucket": "source_bucket", "group": "source_group",
    "course_nature": "course_nature", "study_year": "study_year",
    "section": "section", "offered_to": "offered_to",
    "offered_by": "offered_by", "profileid": "profile_id",
    "course_ref_id": "course_ref_id", "registerdate": "register_date",
    "name": "student_name",
}

def preview_src_registration_import(filename, raw, actor_user_id):
    """Preview the university SRC export, retaining each original L/T/P/S row."""
    if not raw:
        raise ValueError("Uploaded file is empty.")
    if len(raw) > MAX_BYTES:
        raise ValueError("File exceeds 15 MiB.")
    if Path(filename).suffix.lower() not in (".xlsx", ".xlsm"):
        raise ValueError("SRC import requires the original XLSX workbook.")
    digest = hashlib.sha256(raw).hexdigest()
    db = SessionLocal()
    try:
        uploader = db.query(User).filter(User.user_id == actor_user_id).first()
        if not uploader:
            raise ValueError("HOD account not found.")
        duplicate = db.query(AcademicImportBatch).filter(
            AcademicImportBatch.source_sha256 == digest,
            AcademicImportBatch.import_type == "SRC_REGISTRATIONS",
            AcademicImportBatch.status.in_(["PREVIEWED", "APPROVED"])
        ).first()
        if duplicate:
            raise ValueError(f"Duplicate SRC file; batch {duplicate.id} already exists.")
        book = pd.ExcelFile(BytesIO(raw))
        if "Sheet1" not in book.sheet_names:
            raise ValueError("Expected source sheet 'Sheet1' was not found.")
        frame = pd.read_excel(BytesIO(raw), sheet_name="Sheet1", dtype=object)
        frame.columns = [str(c).strip().lower().replace(" ", "_") for c in frame.columns]
        if len(frame.columns) != len(set(frame.columns)):
            raise ValueError("SRC sheet contains duplicate column headers after normalization.")
        if frame.empty:
            raise ValueError("The SRC worksheet contains no registration rows.")
        missing = sorted(SRC_REQUIRED - set(frame.columns))
        if missing:
            raise ValueError("SRC sheet is missing required source columns: " + ", ".join(missing))
        unknown = sorted(set(frame.columns) - set(SRC_ALIASES))
        if unknown:
            raise ValueError("Unmapped SRC columns require HOD review: " + ", ".join(unknown))
        students = {x[0] for x in db.query(Student.student_id).all()}
        courses = {x.course_code.strip().upper(): x for x in db.query(AcademicCourse).all()}
        seen_components = set()
        groups = {}
        prepared = []
        for idx, source in frame.iterrows():
            raw_data = {str(c): clean(source.get(c)) for c in frame.columns}
            d = {SRC_ALIASES[k]: v for k, v in raw_data.items()}
            errors = []
            sid = d.get("student_id", "")
            code = d.get("course_code", "").strip().upper()
            year = d.get("academic_year", "")
            semester = d.get("semester", "")
            component = d.get("component", "").strip().upper()
            if not sid or sid not in students:
                errors.append("University ID is missing or not in the student roster.")
            if not code or code not in courses:
                errors.append("Course code is missing or not in the approved course catalogue.")
            elif not courses[code].is_active:
                errors.append("Course is archived in the course catalogue.")
            if not year or not semester:
                errors.append("Academic year and semester are required.")
            if component not in {"L", "T", "P", "S"}:
                errors.append("LTPS component must be one of L, T, P, or S.")
            key = (sid, code, year, semester)
            component_key = key + (component,)
            if component_key in seen_components:
                errors.append("Duplicate student-course-period-component source row.")
            seen_components.add(component_key)
            groups.setdefault(key, []).append(len(prepared))
            prepared.append((idx + 2, raw_data, d, errors, key, component))
        # Registration-level metadata must agree across component rows.
        for key in groups:
            matching = [prepared[i] for i in groups[key]]
            for field in ("name", "coursedesc", "bucket", "group", "course_nature", "study_year", "section", "registerdate", "course_ref_id", "offered_to", "offered_by"):
                values = {x[1].get(field, "") for x in matching if x[1].get(field, "")}
                if len(values) > 1:
                    for item in matching:
                        item[3].append("Conflicting source values for " + field + "; HOD review required.")
        batch = AcademicImportBatch(
            import_type="SRC_REGISTRATIONS", source_filename=Path(filename).name,
            source_sha256=digest, uploaded_by=uploader.id, status="PREVIEWED",
            total_rows=len(prepared),
            valid_rows=sum(not x[3] for x in prepared),
            invalid_rows=sum(bool(x[3]) for x in prepared))
        db.add(batch)
        db.flush()
        for rowno, raw_data, normalized, errors, key, component in prepared:
            # Store every original source column and its values, not just mapped fields.
            db.add(AcademicImportRow(
                batch_id=batch.id, source_sheet="Sheet1", source_row=rowno,
                normalized_data=json.dumps({"source": raw_data, "normalized": normalized}, ensure_ascii=False),
                validation_errors=json.dumps(errors, ensure_ascii=False),
                status="VALID" if not errors else "INVALID"))
        db.commit()
        grouped_preview = []
        for key, indexes in list(groups.items())[:100]:
            matching = [prepared[i] for i in indexes]
            grouped_preview.append({
                "student_id": key[0], "course_code": key[1],
                "academic_year": key[2], "semester": key[3],
                "components": [x[5] for x in matching],
                "source_rows": [x[0] for x in matching],
                "source_row_count": len(matching),
                "distinct_component_count": len(set(x[5] for x in matching)),
                "errors": [err for x in matching for err in x[3]],
            })
        return {
            "batch_id": batch.id, "filename": batch.source_filename,
            "sha256": digest, "status": batch.status,
            "source_rows": batch.total_rows, "valid_source_rows": batch.valid_rows,
            "invalid_source_rows": batch.invalid_rows,
            "distinct_student_course_terms": len(groups),
            "approval_required": True,
            "grouped_preview": grouped_preview,
            "source_sheet": "Sheet1",
            "ignored_sheets": [x for x in book.sheet_names if x != "Sheet1"],
            "note": "Every L/T/P/S source row is retained. One course registration is created per student, course, academic year and semester. Bucket/Group are preserved as source labels and are not treated as verified degree category or specialization."
        }
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def approve_src_registration_import(batch_id, actor_user_id):
    db = SessionLocal()
    try:
        approver = db.query(User).filter(User.user_id == actor_user_id).first()
        batch = db.query(AcademicImportBatch).filter(
            AcademicImportBatch.id == batch_id,
            AcademicImportBatch.import_type == "SRC_REGISTRATIONS"
        ).with_for_update().first()
        if not batch:
            raise LookupError("SRC import batch not found.")
        if batch.status != "PREVIEWED":
            raise ValueError("Only PREVIEWED SRC batches can be approved.")
        if batch.invalid_rows:
            raise ValueError("SRC batch has invalid rows. Correct the source and preview a new file.")
        rows = db.query(AcademicImportRow).filter(
            AcademicImportRow.batch_id == batch.id
        ).order_by(AcademicImportRow.source_row).all()
        if len(rows) != batch.total_rows or any(r.status != "VALID" for r in rows):
            raise ValueError("Staged SRC validation is incomplete.")
        grouped = {}
        for row in rows:
            payload = json.loads(row.normalized_data)
            d = payload["normalized"]
            key = (d["student_id"], d["course_code"].strip().upper(),
                   d["academic_year"], d["semester"])
            grouped.setdefault(key, []).append((row, d))
        created = 0
        component_rows = 0
        for key, group in grouped.items():
            sid, code, year, semester = key
            student = db.query(Student).filter(Student.student_id == sid).first()
            course = db.query(AcademicCourse).filter(
                AcademicCourse.course_code == code,
                AcademicCourse.is_active.is_(True)).first()
            if not student or not course:
                raise ValueError("Student or active course catalogue entry changed since preview.")
            existing = db.query(StudentCourseRegistration).filter(
                StudentCourseRegistration.student_id == student.id,
                StudentCourseRegistration.course_id == course.id,
                StudentCourseRegistration.academic_year == year,
                StudentCourseRegistration.semester == semester).first()
            if existing:
                raise ValueError(f"Registration already exists for {sid} / {code} / {year} / {semester}. No SRC rows committed.")
            first = group[0][1]
            registration = StudentCourseRegistration(
                student_id=student.id, course_id=course.id,
                course_code_snapshot=code,
                course_title_snapshot=first.get("course_name") or course.course_name,
                academic_year=year, semester=semester,
                course_category=course.course_category,
                specialization=None,
                applicable_credits=None,
                registration_status="REGISTERED",
                registration_source="src-import:" + str(batch.id))
            db.add(registration)
            db.flush()
            for source_row, d in group:
                component = d["component"].strip().upper()
                db.add(StudentCourseComponent(
                    registration_id=registration.id, component=component,
                    source_file=batch.source_filename, source_sheet=source_row.source_sheet,
                    source_row=source_row.source_row,
                    source_data=json.dumps(json.loads(source_row.normalized_data)["source"], ensure_ascii=False)))
                component_rows += 1
            created += 1
        batch.status = "APPROVED"
        batch.approved_by = approver.id if approver else None
        batch.approved_at = datetime.utcnow()
        db.commit()
        return {
            "batch_id": batch.id, "status": batch.status,
            "registrations_created": created,
            "component_source_rows_preserved": component_rows,
            "source_rows_imported": batch.total_rows,
        }
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
