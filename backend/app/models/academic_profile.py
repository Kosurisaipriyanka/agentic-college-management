from sqlalchemy import Column, Integer, String, Float, ForeignKey
from app.database import Base


class AcademicProfile(Base):
    """Verified academic attributes not yet represented by the legacy Student row."""
    __tablename__ = "academic_profiles"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.id"), unique=True, nullable=False, index=True)
    programme = Column(String, nullable=True)
    current_semester = Column(String, nullable=True)
    section = Column(String, nullable=True)
    specialization = Column(String, nullable=True)
    original_admission_category = Column(String, nullable=True)
    current_academic_category = Column(String, nullable=True)
    cgpa = Column(Float, nullable=True)
    academic_status = Column(String, nullable=True)
