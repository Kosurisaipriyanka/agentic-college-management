from sqlalchemy import Column, Integer, String, ForeignKey, DateTime, Boolean, Text
from datetime import datetime
from app.database import Base


class DetentionHistory(Base):
    __tablename__ = "detention_history"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.id"), nullable=False, index=True)
    academic_year = Column(String, nullable=True)
    semester = Column(String, nullable=True)
    reason = Column(String, nullable=True)
    status = Column(String, nullable=False, default="RECORDED")
    is_verified = Column(Boolean, nullable=False, default=False)
    source_reference = Column(String, nullable=True)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
