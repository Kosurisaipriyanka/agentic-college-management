from sqlalchemy import Column, Integer, ForeignKey, UniqueConstraint
from app.database import Base


class StudentCounsellorAssignment(Base):
    """Explicit mapping between a student and their assigned counsellor."""
    __tablename__ = "student_counsellor_assignments"
    __table_args__ = (
        UniqueConstraint("student_id", name="uq_assignment_student"),
    )

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.id"), nullable=False, index=True)
    counsellor_id = Column(Integer, ForeignKey("counsellors.id"), nullable=False, index=True)
