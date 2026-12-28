
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from passlib.context import CryptContext

from app.database import SessionLocal
from app.models.hod import HOD
from app.models.user import User
from app.models.student import Student
from app.models.attendance import Attendance
from app.models.subject import Subject
from app.models.attendance_sync import AttendanceSync
from app.models.counsellor import Counsellor
from app.models.student_counsellor_assignment import StudentCounsellorAssignment
from app.models.credit_progress import CreditProgress
from app.models.parent import Parent
from app.models.department import Department
from app.routes.credit_progress import credit_payload
from app.utils.auth_utils import require_role


router = APIRouter(
    prefix="/hod",
    tags=["HOD Dashboard"]
)


def attendance_percentage(record):
    """Calculate attendance from verified class counts; missing/invalid data stays unavailable."""
    conducted = record.classes_conducted or 0
    attended = record.classes_attended or 0
    if conducted <= 0 or attended < 0 or attended > conducted:
        return None
    return attended * 100.0 / conducted


def get_status(percentage: float):
    """Return the exact subject-level attendance category."""
    if percentage is None:
        return "NO DATA"
    if percentage < 75:
        return "ALERT"
    if percentage <= 85:
        return "MODERATE"
    return "GOOD"


def classify_student_attendance(records):
    """Classify a student from calculated subject percentages, never treating missing data as GOOD."""
    percentages = [value for value in (attendance_percentage(record) for record in records) if value is not None]
    if not percentages:
        return "NO DATA"
    if any(value < 75 for value in percentages):
        return "ALERT"
    if any(value <= 85 for value in percentages):
        return "MODERATE"
    return "GOOD"


def has_subject_at_or_below_threshold(records, threshold=85):
    """Whether any valid subject is at or below the attendance risk threshold."""
    return any(
        (value := attendance_percentage(record)) is not None and value <= threshold
        for record in records
    )


def has_subject_below_threshold(records, threshold=75):
    """Whether any valid subject is strictly below a low-attendance threshold."""
    return any(
        (value := attendance_percentage(record)) is not None and value < threshold
        for record in records
    )

def get_iot_students(db):
    """Get students from the IoT department using either department name."""
    return db.query(Student).filter(
        Student.department.in_(["IoT", "Internet of Things"])
    ).all()


def calculate_overall_attendance(records):
    """Calculate weighted attendance using classes attended/conducted."""
    valid_records = [
        record for record in records
        if attendance_percentage(record) is not None
    ]
    total_conducted = sum(record.classes_conducted for record in valid_records)
    total_attended = sum(record.classes_attended for record in valid_records)

    if total_conducted == 0:
        return 0.0

    return (total_attended / total_conducted) * 100


@router.get("/dashboard")
def hod_dashboard(
    current_user=Depends(require_role("hod"))
):
    db = SessionLocal()

    try:
        user = db.query(User).filter(
            User.user_id == current_user["user_id"]
        ).first()

        if not user:
            raise HTTPException(
                status_code=404,
                detail="HOD user not found"
            )

        hod = db.query(HOD).filter(
            HOD.user_id == user.id
        ).first()

        students = get_iot_students(db)

        year_summary = {}

        for year in range(1, 5):
            year_students = [
                student for student in students
                if student.year == year
            ]

            year_summary[f"year_{year}"] = {
                "total_students": len(year_students)
            }

        risk_students = []
        subject_risks = []
        student_summary = []

        for student in students:
            student_user = db.query(User).filter(User.id == student.user_id).first()
            credit_record = db.query(CreditProgress).filter(
                CreditProgress.student_id == student.id
            ).first()
            attendance_records = db.query(Attendance).filter(
                Attendance.student_id == student.id
            ).all()

            overall = calculate_overall_attendance(attendance_records)
            has_attendance = any(
                attendance_percentage(record) is not None for record in attendance_records
            )
            student_status = classify_student_attendance(attendance_records)
            student_summary.append({
                "student_id": student.student_id,
                "name": student_user.name if student_user else None,
                "year": student.year,
                "overall_attendance": round(overall, 2) if has_attendance else None,
                "attendance_status": student_status,
                "attendance_subjects": len(attendance_records),
                "credits": credit_payload(credit_record)
            })

            if has_subject_at_or_below_threshold(attendance_records, threshold=85):
                risk_students.append({
                    "student_id": student.student_id,
                    "name": student_user.name if student_user else None,
                    "year": student.year,
                    "attendance": round(overall, 2) if has_attendance else None,
                    "status": student_status
                })

            for record in attendance_records:
                percentage = attendance_percentage(record)
                if percentage is not None and percentage < 85:
                    subject = db.query(Subject).filter(
                        Subject.id == record.subject_id
                    ).first()

                    subject_risks.append({
                        "student_id": student.student_id,
                        "year": student.year,
                        "subject_code": subject.code if subject else None,
                        "subject_name": subject.name if subject else None,
                        "attendance": round(percentage, 2),
                        "status": get_status(percentage)
                    })

        return {
            "hod": user.name,
            "department": "Internet of Things",
            "total_students": len(students),
            "year_summary": year_summary,
            "students": student_summary,
            "attendance_classification": {
                "alert_students": sum(1 for item in student_summary if item["attendance_status"] == "ALERT"),
                "moderate_students": sum(1 for item in student_summary if item["attendance_status"] == "MODERATE"),
                "good_students": sum(1 for item in student_summary if item["attendance_status"] == "GOOD"),
                "no_data_students": sum(1 for item in student_summary if item["attendance_status"] == "NO DATA")
            },
            "risk_students": risk_students,
            "subject_risks": subject_risks
        }

    finally:
        db.close()


@router.get("/students/year/{year}")
def get_students_by_year(
    year: int,
    current_user=Depends(require_role("hod"))
):
    if year not in range(1, 5):
        raise HTTPException(
            status_code=400,
            detail="Year must be between 1 and 4"
        )

    db = SessionLocal()

    try:
        students = db.query(Student).filter(
            Student.department.in_(["IoT", "Internet of Things"]),
            Student.year == year
        ).all()

        result = []

        for student in students:
            user = db.query(User).filter(
                User.id == student.user_id
            ).first()

            credit_record = db.query(CreditProgress).filter(
                CreditProgress.student_id == student.id
            ).first()
            result.append({
                "student_id": student.student_id,
                "name": user.name if user else None,
                "year": student.year,
                "credits": credit_payload(credit_record),
                "phone": student.phone,
                "parent_phone": student.parent_phone
            })

        return {
            "department": "Internet of Things",
            "year": year,
            "total_students": len(result),
            "students": result
        }

    finally:
        db.close()


@router.get("/risk-students")
def get_risk_students(
    current_user=Depends(require_role("hod"))
):
    db = SessionLocal()

    try:
        students = get_iot_students(db)
        risk_students = []

        for student in students:
            attendance_records = db.query(Attendance).filter(
                Attendance.student_id == student.id
            ).all()

            overall = calculate_overall_attendance(attendance_records)

            if has_subject_at_or_below_threshold(attendance_records, threshold=85):
                user = db.query(User).filter(
                    User.id == student.user_id
                ).first()

                risk_subjects = [
                    record for record in attendance_records
                    if (attendance_percentage(record) is not None)
                    and attendance_percentage(record) <= 85
                ]
                risk_students.append({
                    "student_id": student.student_id,
                    "name": user.name if user else None,
                    "year": student.year,
                    "attendance": round(overall, 2),
                    "status": classify_student_attendance(attendance_records),
                    "risk_subject_count": len(risk_subjects)
                })

        return {
            "department": "Internet of Things",
            "total_risk_students": len(risk_students),
            "students": risk_students
        }

    finally:
        db.close()


@router.get("/academic-risk")
def get_academic_risk(
    current_user=Depends(require_role("hod"))
):
    """Return attendance-only risk; marks and backlog data are intentionally excluded."""
    db = SessionLocal()
    try:
        students = get_iot_students(db)
        risk_students = []
        for student in students:
            user = db.query(User).filter(User.id == student.user_id).first()
            records = db.query(Attendance).filter(Attendance.student_id == student.id).all()
            overall = calculate_overall_attendance(records)
            has_attendance = any(
                attendance_percentage(record) is not None for record in records
            )
            if has_subject_below_threshold(records, threshold=75):
                risk_students.append({
                    "student_id": student.student_id,
                    "name": user.name if user else None,
                    "year": student.year,
                    "attendance": round(overall, 2),
                    "risk_reasons": ["LOW ATTENDANCE"]
                })
        return {
            "department": "Internet of Things",
            "total_academic_risk_students": len(risk_students),
            "students": risk_students
        }
    finally:
        db.close()


@router.get("/attendance-sync-history")
def get_attendance_sync_history(
    current_user=Depends(require_role("hod"))
):
    db = SessionLocal()

    try:
        history = db.query(AttendanceSync).order_by(
            AttendanceSync.uploaded_at.desc()
        ).all()

        return {
            "total_uploads": len(history),
            "history": [
                {
                    "id": record.id,
                    "filename": record.filename,
                    "total_records": record.total_records,
                    "created_records": record.created_records,
                    "updated_records": record.updated_records,
                    "skipped_records": record.skipped_records,
                    "status": record.status,
                    "message": record.message,
                    "uploaded_at": (
                        record.uploaded_at.isoformat()
                        if record.uploaded_at else None
                    )
                }
                for record in history
            ]
        }

    finally:
        db.close()

class CounsellorAssignmentRequest(BaseModel):
    student_id: str = Field(min_length=1, max_length=50)
    counsellor_user_id: str = Field(min_length=1, max_length=50)


@router.post("/assign-counsellor")
def assign_counsellor(
    data: CounsellorAssignmentRequest,
    current_user=Depends(require_role("hod"))
):
    """Assign one IoT student to a counsellor using verified account IDs."""
    db = SessionLocal()
    try:
        student = db.query(Student).filter(
            Student.student_id == data.student_id,
            Student.department.in_(["IoT", "Internet of Things"])
        ).first()
        if not student:
            raise HTTPException(status_code=404, detail="IoT student not found")

        counsellor_user = db.query(User).filter(
            User.user_id == data.counsellor_user_id,
            User.role == "counsellor"
        ).first()
        if not counsellor_user:
            raise HTTPException(status_code=404, detail="Counsellor account not found")

        counsellor = db.query(Counsellor).filter(
            Counsellor.user_id == counsellor_user.id
        ).first()
        if not counsellor:
            raise HTTPException(status_code=404, detail="Counsellor profile not found")

        if counsellor.department.strip().lower() not in {"iot", "internet of things"}:
            raise HTTPException(status_code=400, detail="Counsellor must belong to the IoT department")

        assignment = db.query(StudentCounsellorAssignment).filter(
            StudentCounsellorAssignment.student_id == student.id
        ).first()
        if assignment:
            assignment.counsellor_id = counsellor.id
            action = "updated"
        else:
            assignment = StudentCounsellorAssignment(
                student_id=student.id,
                counsellor_id=counsellor.id
            )
            db.add(assignment)
            action = "created"

        db.commit()
        return {
            "message": f"Counsellor assignment {action}",
            "student_id": student.student_id,
            "counsellor_user_id": counsellor_user.user_id,
            "counsellor_name": counsellor_user.name
        }
    finally:
        db.close()

provision_pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


class ProvisionAccountRequest(BaseModel):
    role: str = Field(pattern="^(student|parent|counsellor)$")
    user_id: str = Field(min_length=1, max_length=50)
    name: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=12, max_length=72)
    registration_number: str | None = Field(default=None, max_length=50)
    department: str | None = Field(default=None, max_length=80)


@router.post("/provision-account")
def provision_account(
    data: ProvisionAccountRequest,
    current_user=Depends(require_role("hod"))
):
    """Create or reset one account; passwords are stored only as bcrypt hashes."""
    db = SessionLocal()
    try:
        role = data.role.strip().lower()
        supplied_id = data.user_id.strip()
        name = data.name.strip()
        if role == "student":
            if not data.registration_number or supplied_id != data.registration_number.strip():
                raise HTTPException(status_code=400, detail="Student user ID must exactly match the registration number")
            student = db.query(Student).filter(
                Student.student_id == supplied_id,
                Student.department.in_(["IoT", "Internet of Things"])
            ).first()
            if not student:
                raise HTTPException(status_code=404, detail="IoT student record must be imported before provisioning")
            user = db.query(User).filter(User.id == student.user_id).first()
            if not user:
                raise HTTPException(status_code=409, detail="Student profile has no linked user account")
            conflict = db.query(User).filter(User.user_id == supplied_id, User.id != user.id).first()
            if conflict:
                raise HTTPException(status_code=409, detail="This user ID is already assigned to another account")
            user.user_id = supplied_id
            user.name = name
            user.role = "student"
            user.password_hash = provision_pwd_context.hash(data.password)
            db.commit()
            return {"message": "Student account provisioned", "user_id": user.user_id, "role": user.role}

        if role == "parent":
            if not data.registration_number:
                raise HTTPException(status_code=400, detail="Parent account requires the linked student registration number")
            registration_number = data.registration_number.strip()
            expected_id = "PAR_" + registration_number
            if supplied_id != expected_id:
                raise HTTPException(status_code=400, detail="Parent user ID must be " + expected_id)
            student = db.query(Student).filter(
                Student.student_id == registration_number,
                Student.department.in_(["IoT", "Internet of Things"])
            ).first()
            if not student:
                raise HTTPException(status_code=404, detail="IoT student not found")
            student_user = db.query(User).filter(User.id == student.user_id).first()
            if not student_user:
                raise HTTPException(status_code=409, detail="Student account is not linked")
            parent_name = student_user.name + "'s Parent"
            user = db.query(User).filter(User.user_id == expected_id).first()
            parent = db.query(Parent).filter(Parent.student_id == student.id).first()
            if user and (not parent or parent.user_id != user.id):
                raise HTTPException(status_code=409, detail="Parent user ID is already used by another account")
            if parent and user and parent.user_id != user.id:
                raise HTTPException(status_code=409, detail="This student already has a different parent login")
            if not user:
                user = User(user_id=expected_id, name=parent_name, password_hash=provision_pwd_context.hash(data.password), role="parent")
                db.add(user)
                db.flush()
            else:
                user.name = parent_name
                user.password_hash = provision_pwd_context.hash(data.password)
                user.role = "parent"
            if not parent:
                parent = Parent(user_id=user.id, student_id=student.id, phone=None)
                db.add(parent)
            else:
                parent.user_id = user.id
            db.commit()
            return {"message": "Parent account provisioned", "user_id": user.user_id, "role": user.role}

        if role == "counsellor":
            if not supplied_id.isdigit() or len(supplied_id) != 4:
                raise HTTPException(status_code=400, detail="Use the verified 4-digit employee ID from the staff workbook")
            if not data.department or data.department.strip().lower() not in {"iot", "internet of things"}:
                raise HTTPException(status_code=400, detail="Counsellor department must be verified as IoT")
            user = db.query(User).filter(User.user_id == supplied_id).first()
            if user and user.role != "counsellor":
                raise HTTPException(status_code=409, detail="User ID belongs to a different role")
            if not user:
                user = User(user_id=supplied_id, name=name, password_hash=provision_pwd_context.hash(data.password), role="counsellor")
                db.add(user)
                db.flush()
            else:
                user.name = name
                user.password_hash = provision_pwd_context.hash(data.password)
            profile = db.query(Counsellor).filter(Counsellor.user_id == user.id).first()
            if not profile:
                profile = Counsellor(user_id=user.id, department="Internet of Things")
                db.add(profile)
            else:
                profile.department = "Internet of Things"
            db.commit()
            return {"message": "Counsellor account provisioned", "user_id": user.user_id, "role": user.role}

        raise HTTPException(status_code=400, detail="Unsupported account role")
    except HTTPException:
        db.rollback()
        raise
    except Exception:
        db.rollback()
        raise HTTPException(status_code=500, detail="Account provisioning failed")
    finally:
        db.close()

