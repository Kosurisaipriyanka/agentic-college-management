from sqlalchemy import Column, Integer, String, ForeignKey, UniqueConstraint
from app.database import Base


class SpecializationCourseMapping(Base):
    """A course's place in a specific specialization and degree pathway."""
    __tablename__ = "specialization_course_mappings"
    __table_args__ = (
        UniqueConstraint(
            "specialization", "course_code", "degree_category", "curriculum_version",
            name="uq_specialization_course_pathway_version",
        ),
    )

    id = Column(Integer, primary_key=True, index=True)
    course_id = Column(Integer, ForeignKey("academic_courses.id"), nullable=True, index=True)
    specialization = Column(String, nullable=False, index=True)
    course_category = Column(String, nullable=False, index=True)
    course_code = Column(String, nullable=False, index=True)
    course_name = Column(String, nullable=False)
    degree_category = Column(String, nullable=False, index=True)
    credits = Column(Integer, nullable=False)
    curriculum_version = Column(String, nullable=False, default="Y23")
    source_file = Column(String, nullable=False)
    source_sheet = Column(String, nullable=False)
    source_row = Column(Integer, nullable=False)
