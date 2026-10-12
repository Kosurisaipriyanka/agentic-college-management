from sqlalchemy import Column, Integer, String, ForeignKey
from app.database import Base


class HOD(Base):
    __tablename__ = "hods"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), unique=True, nullable=False)

    department_id = Column(
        Integer,
        ForeignKey("departments.id"),
        nullable=False
    )

    phone = Column(String, nullable=True)