from datetime import datetime
from sqlalchemy import Column, Integer, String, Float, DateTime, ForeignKey, Text, UniqueConstraint
from app.database import Base


class OfficialResultEvidence(Base):
    """Verbatim course-result evidence imported from the university result export."""
    __tablename__ = "official_result_evidence"
    __table_args__ = (
        UniqueConstraint("student_id", "academic_year", "semester", "course_code",
                         name="uq_official_result_student_period_course"),
    )

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.id"), nullable=False, index=True)
    academic_year = Column(String, nullable=False, index=True)
    semester = Column(String, nullable=False, index=True)
    course_code = Column(String, nullable=False, index=True)
    raw_result_cell = Column(Text, nullable=False)
    parsed_grade = Column(String, nullable=True)
    parsed_earned_credits = Column(Float, nullable=True)
    raw_course_classification = Column(String, nullable=True)
    attempt_credits = Column(Float, nullable=True)
    obtained_credits_total = Column(Float, nullable=True)
    source_file = Column(String, nullable=False)
    source_sheet = Column(String, nullable=False, default="CSV")
    source_row = Column(Integer, nullable=False)
    imported_at = Column(DateTime, default=datetime.utcnow, nullable=False)
