from sqlalchemy import Column, Integer, String, ForeignKey, DateTime, Text
from datetime import datetime
from app.database import Base


class AcademicCategoryHistory(Base):
    __tablename__ = "academic_category_history"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.id"), nullable=False, index=True)
    previous_category = Column(String, nullable=False)
    new_category = Column(String, nullable=False)
    reason = Column(String, nullable=False)
    triggering_event_type = Column(String, nullable=False)
    triggering_event_id = Column(Integer, nullable=False)
    changed_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    changed_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    notes = Column(Text, nullable=True)
