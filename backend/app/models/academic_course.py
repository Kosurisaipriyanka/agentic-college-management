from sqlalchemy import Column, Integer, String, Boolean, ForeignKey, Text
from app.database import Base


class AcademicCourse(Base):
    """Course catalogue; offerings are not treated as student registrations."""
    __tablename__ = "academic_courses"

    id = Column(Integer, primary_key=True, index=True)
    course_code = Column(String, unique=True, nullable=False, index=True)
    course_name = Column(String, nullable=False)
    course_category = Column(String, nullable=True)
    course_type = Column(String, nullable=True)
    applicable_semester = Column(String, nullable=True)
    regular_credits = Column(Integer, nullable=True)
    honors_credits = Column(Integer, nullable=True)
    prerequisites = Column(Text, nullable=True)
    curriculum_version = Column(String, nullable=True)
    is_active = Column(Boolean, nullable=False, default=True)
