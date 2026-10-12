from sqlalchemy import Column, Integer, String, ForeignKey
from app.database import Base


class Parent(Base):
    __tablename__ = "parents"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), unique=True, nullable=False)

    student_id = Column(Integer, ForeignKey("students.id"), nullable=False)
    phone = Column(String, nullable=True)