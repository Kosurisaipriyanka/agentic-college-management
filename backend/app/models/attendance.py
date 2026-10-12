from sqlalchemy import Column, Integer, Float, DateTime, ForeignKey
from datetime import datetime
from app.database import Base


class Attendance(Base):
    __tablename__ = "attendance"

    id = Column(Integer, primary_key=True, index=True)

    student_id = Column(
        Integer,
        ForeignKey("students.id"),
        nullable=False
    )

    subject_id = Column(
        Integer,
        ForeignKey("subjects.id"),
        nullable=False
    )

    classes_conducted = Column(Integer, nullable=False)
    classes_attended = Column(Integer, nullable=False)

    percentage = Column(Float, nullable=False)

    updated_at = Column(
        DateTime,
        default=datetime.utcnow
    )