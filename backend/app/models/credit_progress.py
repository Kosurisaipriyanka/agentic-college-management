from datetime import datetime
from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, UniqueConstraint
from app.database import Base


class CreditProgress(Base):
    __tablename__ = "credit_progress"
    __table_args__ = (UniqueConstraint("student_id", name="uq_credit_progress_student"),)

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.id"), nullable=False, index=True)
    program_type = Column(String, nullable=True)  # REGULAR or HONORS; unset until verified
    completed_credits = Column(Integer, nullable=True)
    updated_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
