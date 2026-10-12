from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey
from datetime import datetime

from app.database import Base


class CounsellingRecord(Base):
    __tablename__ = "counselling_records"

    id = Column(Integer, primary_key=True, index=True)

    student_id = Column(
        Integer,
        ForeignKey("students.id"),
        nullable=False
    )

    counsellor_id = Column(
        Integer,
        ForeignKey("counsellors.id"),
        nullable=False
    )

    parent_name = Column(String, nullable=True)

    meeting_date = Column(
        DateTime,
        default=datetime.utcnow
    )

    reason = Column(String, nullable=False)

    notes = Column(Text, nullable=True)

    follow_up_required = Column(
        String,
        default="NO"
    )