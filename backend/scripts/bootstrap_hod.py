"""One-time bootstrap for the verified HOD account.

Set HOD_USER_ID, HOD_NAME and HOD_PASSWORD in the environment before running.
Never commit these values or print the password.
"""
import os
import sys

from passlib.context import CryptContext

from app.database import Base, SessionLocal, engine
from app.models import Department, HOD, User

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def main():
    user_id = os.getenv("HOD_USER_ID", "").strip()
    name = os.getenv("HOD_NAME", "").strip()
    password = os.getenv("HOD_PASSWORD", "")
    if len(user_id) != 4 or not user_id.isdigit():
        raise SystemExit("HOD_USER_ID must be the verified 4-digit employee ID.")
    if not name:
        raise SystemExit("HOD_NAME is required.")
    if len(password) < 12 or len(password.encode("utf-8")) > 72:
        raise SystemExit("HOD_PASSWORD must be 12-72 UTF-8 bytes.")

    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.user_id == user_id).first()
        if user and user.role != "hod":
            raise SystemExit("That user ID already belongs to a non-HOD account; refusing to change its role.")
        if not user:
            user = User(user_id=user_id, name=name, role="hod", password_hash=pwd_context.hash(password))
            db.add(user)
            db.flush()
        else:
            user.name = name
            user.password_hash = pwd_context.hash(password)

        department = db.query(Department).filter(Department.name.ilike("internet of things")).first()
        if not department:
            department = db.query(Department).filter(Department.code.ilike("iot")).first()
        if not department:
            department = Department(name="Internet of Things", code="IoT")
            db.add(department)
            db.flush()

        profile = db.query(HOD).filter(HOD.user_id == user.id).first()
        if not profile:
            db.add(HOD(user_id=user.id, department_id=department.id))
        else:
            profile.department_id = department.id
        db.commit()
        print("HOD account is ready. Sign in using the configured employee ID and password.")
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    main()
