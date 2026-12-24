from sqlalchemy import Column, Integer, String, Float, ForeignKey, DateTime, UniqueConstraint
from datetime import datetime
from app.database import Base


class StudentMark(Base):
    __tablename__ = "student_marks"
    __table_args__ = (
        UniqueConstraint("registration_id", "assessment_name", name="uq_registration_assessment"),
    )

    id = Column(Integer, primary_key=True, index=True)
    registration_id = Column(Integer, ForeignKey("student_course_registrations.id"), nullable=False, index=True)
    assessment_name = Column(String, nullable=False)
    marks_obtained = Column(Float, nullable=True)
    maximum_marks = Column(Float, nullable=True)
    grade = Column(String, nullable=True)
    result = Column(String, nullable=True)
    recorded_at = Column(DateTime, default=datetime.utcnow, nullable=False)
