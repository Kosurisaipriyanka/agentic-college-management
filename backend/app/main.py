import os

from sqlalchemy import inspect, text
from fastapi import FastAPI

from app.database import Base, engine
from app.models.user import User
from app.models.student import Student
from app.models.parent import Parent
from app.models.counsellor import Counsellor
from app.models.attendance import Attendance
from app.routes.attendance import router as attendance_router
from app.routes.test_data import router as test_data_router
from app.routes.students import router as students_router
from app.routes.auth import router as auth_router
from app.routes.student import router as student_router
from app.routes.parent import router as parent_router
from app.routes.counsellor import router as counsellor_router
from app.routes.counselling import router as counselling_router
from app.routes.message import router as message_router
from app.routes.hod import router as hod_router
from app.routes.marks import router as marks_router
from app.routes import voice_message
import app.models

Base.metadata.create_all(bind=engine)


def ensure_password_change_column():
    """Add the first-login flag to existing SQLite databases safely."""
    inspector = inspect(engine)
    if "users" in inspector.get_table_names():
        columns = {column["name"] for column in inspector.get_columns("users")}
        if "must_change_password" not in columns:
            with engine.begin() as connection:
                connection.execute(text(
                    "ALTER TABLE users ADD COLUMN must_change_password BOOLEAN NOT NULL DEFAULT 0"
                ))


ensure_password_change_column()

app = FastAPI(title="Agentic College Management System", version="1.1.0")
app.include_router(attendance_router)
# Seed/test endpoints create accounts with development credentials. Keep them
# disabled unless a developer explicitly enables them in a local .env file.
if os.getenv("ENABLE_TEST_DATA_ROUTES", "false").strip().lower() in {"1", "true", "yes"}:
    app.include_router(test_data_router)
app.include_router(students_router)
app.include_router(auth_router)
app.include_router(student_router)
app.include_router(parent_router)
app.include_router(counsellor_router)
app.include_router(counselling_router)
app.include_router(message_router)
app.include_router(hod_router)
app.include_router(marks_router)
app.include_router(voice_message.router)


@app.get("/")
def root():
    return {"message": "Agentic College Management API is running"}


@app.get("/health")
def health():
    return {"status": "healthy"}
