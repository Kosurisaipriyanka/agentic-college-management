import os
os.environ.setdefault("JWT_SECRET_KEY", "academic-test-secret")
os.environ.setdefault("DATABASE_URL", "sqlite:///./academic-category-test.db")

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.models
from app.database import Base
from app.models.user import User
from app.models.student import Student
from app.models.academic_profile import AcademicProfile
from app.models.backlog_history import BacklogHistory
from app.models.academic_category_history import AcademicCategoryHistory
from app.models.credit_progress import CreditProgress
from app.services.academic_category_service import apply_permanent_honors_conversion


def make_db():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine)()


def test_verified_backlog_permanently_converts_honors_once():
    db = make_db()
    try:
        user = User(user_id="test-student", name="Test Student", password_hash="x", role="student")
        db.add(user)
        db.flush()
        student = Student(user_id=user.id, student_id="TEST001", department="IoT", year=3)
        db.add(student)
        db.flush()
        profile = AcademicProfile(
            student_id=student.id,
            original_admission_category="HONORS",
            current_academic_category="HONORS",
        )
        credits = CreditProgress(student_id=student.id, program_type="HONORS", completed_credits=100)
        backlog = BacklogHistory(
            student_id=student.id, course_code="TEST101", status="ACTIVE", is_verified=True
        )
        db.add_all([profile, credits, backlog])
        db.flush()

        assert apply_permanent_honors_conversion(db, student.id, "BACKLOG", backlog.id)
        db.flush()
        assert profile.current_academic_category == "REGULAR"
        assert credits.program_type == "REGULAR"
        assert db.query(AcademicCategoryHistory).filter_by(student_id=student.id).count() == 1

        assert not apply_permanent_honors_conversion(db, student.id, "BACKLOG", backlog.id)
        db.flush()
        assert db.query(AcademicCategoryHistory).filter_by(student_id=student.id).count() == 1
    finally:
        db.close()


def test_unverified_backlog_does_not_convert_honors():
    db = make_db()
    try:
        user = User(user_id="test-student-2", name="Test Student", password_hash="x", role="student")
        db.add(user)
        db.flush()
        student = Student(user_id=user.id, student_id="TEST002", department="IoT", year=3)
        db.add(student)
        db.flush()
        profile = AcademicProfile(
            student_id=student.id,
            original_admission_category="HONORS",
            current_academic_category="HONORS",
        )
        backlog = BacklogHistory(
            student_id=student.id, course_code="TEST102", status="PENDING", is_verified=False
        )
        db.add_all([profile, backlog])
        db.flush()

        assert not apply_permanent_honors_conversion(db, student.id, "BACKLOG", backlog.id)
        assert profile.current_academic_category == "HONORS"
        assert db.query(AcademicCategoryHistory).filter_by(student_id=student.id).count() == 0
    finally:
        db.close()
