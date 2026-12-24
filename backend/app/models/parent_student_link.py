from sqlalchemy import Column, Integer, ForeignKey, UniqueConstraint
from app.database import Base


class ParentStudentLink(Base):
    """Supports multiple parents per student and multiple children per parent."""
    __tablename__ = "parent_student_links"
    __table_args__ = (UniqueConstraint("parent_id", "student_id", name="uq_parent_student_link"),)

    id = Column(Integer, primary_key=True, index=True)
    parent_id = Column(Integer, ForeignKey("parents.id"), nullable=False, index=True)
    student_id = Column(Integer, ForeignKey("students.id"), nullable=False, index=True)
