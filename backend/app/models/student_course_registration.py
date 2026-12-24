from sqlalchemy import Column, Integer, String, ForeignKey, UniqueConstraint
from app.database import Base


class StudentCourseRegistration(Base):
    __tablename__ = "student_course_registrations"
    __table_args__ = (
        UniqueConstraint(
            "student_id", "course_id", "academic_year", "semester",
            name="uq_student_course_academic_period"
        ),
    )

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.id"), nullable=False, index=True)
    course_id = Column(Integer, ForeignKey("academic_courses.id"), nullable=False, index=True)
    course_code_snapshot = Column(String, nullable=False)
    course_title_snapshot = Column(String, nullable=True)
    academic_year = Column(String, nullable=False, index=True)
    semester = Column(String, nullable=False, index=True)
    course_category = Column(String, nullable=True)
    specialization = Column(String, nullable=True)
    applicable_credits = Column(Integer, nullable=True)
    registration_status = Column(String, nullable=False, default="REGISTERED")
    registration_source = Column(String, nullable=True)
