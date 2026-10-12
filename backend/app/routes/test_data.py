from fastapi import APIRouter
from pydantic import BaseModel
from app.database import SessionLocal
from app.models.user import User
from app.models.student import Student
from app.models.department import Department
from app.models.subject import Subject
from app.models.parent import Parent
from app.models.counsellor import Counsellor
from app.models.hod import HOD


router = APIRouter(
    prefix="/test-data",
    tags=["Test Data"]
)


class StudentData(BaseModel):
    student_uni_id: str
    name: str
    department: str
    year: int


class SubjectData(BaseModel):
    coursecode: str
    name: str
    department_code: str
    department_name: str
    year: int


@router.post("/student")
def create_test_student(data: StudentData):

    db = SessionLocal()

    try:
        existing = db.query(Student).filter(
            Student.student_id == data.student_uni_id
        ).first()

        if existing:
            return {
                "message": "Student already exists",
                "student_id": existing.student_id
            }

        user = User(
            user_id=f"STU_{data.student_uni_id}",
            name=data.name,
            password_hash="test_password",
            role="student"
        )

        db.add(user)
        db.commit()
        db.refresh(user)

        student = Student(
            user_id=user.id,
            student_id=data.student_uni_id,
            department=data.department,
            year=data.year
        )

        db.add(student)
        db.commit()

        return {
            "message": "Test student created",
            "student_id": data.student_uni_id,
            "user_id": user.id
        }

    finally:
        db.close()


@router.post("/subject")
def create_test_subject(data: SubjectData):

    db = SessionLocal()

    try:
        department = db.query(Department).filter(
            Department.code == data.department_code
        ).first()

        if not department:
            department = Department(
                name=data.department_name,
                code=data.department_code
            )

            db.add(department)
            db.commit()
            db.refresh(department)

        existing = db.query(Subject).filter(
            Subject.code == data.coursecode
        ).first()

        if existing:
            return {
                "message": "Subject already exists",
                "coursecode": existing.code
            }

        subject = Subject(
            name=data.name,
            code=data.coursecode,
            department_id=department.id,
            year=data.year
        )

        db.add(subject)
        db.commit()

        return {
            "message": "Test subject created",
            "coursecode": data.coursecode
        }

    finally:
        db.close()

@router.post("/parent")
def create_test_parent():

    db = SessionLocal()

    try:
        student = db.query(Student).filter(
            Student.student_id == "2300100026"
        ).first()

        if not student:
            return {
                "error": "Test student not found"
            }

        existing = db.query(Parent).filter(
            Parent.student_id == student.id
        ).first()

        if existing:
            return {
                "message": "Parent already exists",
                "parent_id": existing.id
            }

        user = User(
            user_id="PARENT_001",
            name="Test Parent",
            password_hash="test_password",
            role="parent"
        )

        db.add(user)
        db.commit()
        db.refresh(user)

        parent = Parent(
            user_id=user.id,
            student_id=student.id,
            phone="9999999999"
        )

        db.add(parent)
        db.commit()
        db.refresh(parent)

        return {
            "message": "Test parent created",
            "user_id": user.user_id,
            "student_id": student.student_id,
            "parent_id": parent.id
        }

    finally:
        db.close()


@router.post("/counsellor")
def create_test_counsellor():

    db = SessionLocal()

    try:
        department = db.query(Department).filter(
            Department.code == "IOT"
        ).first()

        if not department:
            return {
                "error": "IoT department not found"
            }

        existing_user = db.query(User).filter(
            User.user_id == "COUNSELLOR_001"
        ).first()

        if existing_user:
            return {
                "message": "Test counsellor already exists",
                "user_id": "COUNSELLOR_001"
            }

        user = User(
            user_id="COUNSELLOR_001",
            name="Test Counsellor",
            password_hash="test_password",
            role="counsellor"
        )

        db.add(user)
        db.commit()
        db.refresh(user)

        counsellor = Counsellor(
            user_id=user.id,
            department="IoT",
            phone="9999999998"
        )

        db.add(counsellor)
        db.commit()
        db.refresh(counsellor)

        return {
            "message": "Test counsellor created",
            "user_id": user.user_id,
            "name": user.name,
            "department": counsellor.department
        }

    finally:
        db.close()

@router.post("/hod")
def create_test_hod():

    db = SessionLocal()

    try:
        department = db.query(Department).filter(
            Department.code == "IOT"
        ).first()

        if not department:
            return {
                "error": "IoT department not found"
            }

        existing_user = db.query(User).filter(
            User.user_id == "HOD_001"
        ).first()

        if existing_user:
            return {
                "message": "Test HOD already exists",
                "user_id": "HOD_001"
            }

        user = User(
            user_id="HOD_001",
            name="Test HOD",
            password_hash="test_password",
            role="hod"
        )

        db.add(user)
        db.commit()
        db.refresh(user)

        hod = HOD(
            user_id=user.id,
            department_id=department.id,
            phone="9999999997"
        )

        db.add(hod)
        db.commit()
        db.refresh(hod)

        return {
            "message": "Test HOD created",
            "user_id": user.user_id,
            "name": user.name,
            "department": department.name
        }

    finally:
        db.close()