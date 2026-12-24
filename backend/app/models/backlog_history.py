from sqlalchemy import Column, Integer, String, ForeignKey, DateTime, Boolean, Text
from datetime import datetime
from app.database import Base


class BacklogHistory(Base):
    __tablename__ = "backlog_history"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.id"), nullable=False, index=True)
    registration_id = Column(Integer, ForeignKey("student_course_registrations.id"), nullable=True)
    course_code = Column(String, nullable=False)
    course_name = Column(String, nullable=True)
    original_semester = Column(String, nullable=True)
    status = Column(String, nullable=False, default="ACTIVE")
    is_verified = Column(Boolean, nullable=False, default=False)
    source_reference = Column(String, nullable=True)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    cleared_at = Column(DateTime, nullable=True)
