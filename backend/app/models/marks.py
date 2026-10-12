from sqlalchemy import Column, Integer, Float, String, ForeignKey

from app.database import Base


class Marks(Base):
    __tablename__ = "marks"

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

    exam_type = Column(
        String,
        nullable=False
    )

    marks_obtained = Column(
        Float,
        nullable=False
    )

    max_marks = Column(
        Float,
        nullable=False
    )

    grade = Column(
        String,
        nullable=True
    )

    status = Column(
        String,
        default="PASS"
    )
