from sqlalchemy import Column, Integer, String, ForeignKey
from app.database import Base


class Student(Base):
    __tablename__ = "students"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), unique=True, nullable=False)

    student_id = Column(String, unique=True, index=True, nullable=False)
    department = Column(String, nullable=False)
    year = Column(Integer, nullable=False)
    phone = Column(String, nullable=True)
    parent_phone = Column(String, nullable=True)