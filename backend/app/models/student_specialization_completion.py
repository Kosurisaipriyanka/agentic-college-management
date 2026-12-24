from datetime import datetime
from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, UniqueConstraint
from app.database import Base


class StudentSpecializationCompletion(Base):
    """Imported evidence of a completed specialization course; not an official category."""
    __tablename__ = "student_specialization_completions"
    __table_args__ = (
        UniqueConstraint("student_id", "course_code", "curriculum_version",
                         name="uq_student_specialization_completion"),
    )

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.id"), nullable=False, index=True)
    specialization = Column(String, nullable=False, index=True)
    course_category = Column(String, nullable=False, index=True)
    course_type = Column(String, nullable=False)  # Source label: Regular / Advanced
    course_code = Column(String, nullable=False, index=True)
    course_name = Column(String, nullable=False)
    grade = Column(String, nullable=True)
    earned_credits = Column(Integer, nullable=False)
    category_evidence = Column(String, nullable=False)
    curriculum_version = Column(String, nullable=False, default="Y23")
    source_file = Column(String, nullable=False)
    source_sheet = Column(String, nullable=False)
    source_row = Column(Integer, nullable=False)
    imported_at = Column(DateTime, default=datetime.utcnow, nullable=False)
