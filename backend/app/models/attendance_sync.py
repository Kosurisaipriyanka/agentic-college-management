
from datetime import datetime

from sqlalchemy import Column, Integer, String, DateTime, ForeignKey

from app.database import Base


class AttendanceSync(Base):
    __tablename__ = "attendance_sync_history"

    id = Column(Integer, primary_key=True, index=True)

    filename = Column(String, nullable=False)

    uploaded_by = Column(
        Integer,
        ForeignKey("users.id"),
        nullable=True
    )

    total_records = Column(Integer, default=0)
    created_records = Column(Integer, default=0)
    updated_records = Column(Integer, default=0)
    skipped_records = Column(Integer, default=0)

    status = Column(String, default="PENDING")
    message = Column(String, nullable=True)

    uploaded_at = Column(
        DateTime,
        default=datetime.utcnow,
        nullable=False
    )
