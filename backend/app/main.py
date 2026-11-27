from sqlalchemy import inspect, text
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.database import Base, engine
from app.models.user import User
from app.models.student import Student
from app.models.parent import Parent
from app.models.counsellor import Counsellor
from app.models.attendance import Attendance
from app.routes.attendance import router as attendance_router
from app.routes.auth import router as auth_router
from app.routes.bootstrap import router as bootstrap_router
from app.routes.student import router as student_router
from app.routes.parent import router as parent_router
from app.routes.counsellor import router as counsellor_router
from app.routes.counselling import router as counselling_router
from app.routes.message import router as message_router
from app.routes.hod import router as hod_router
from app.routes import voice_message
from app.routes.agent_workflow import router as agent_router
from app.routes.credit_progress import router as credit_progress_router
from app.routes.roster_import import router as roster_import_router
from app.routes.counsellor_mapping_import import router as counsellor_mapping_import_router
import app.models

# Create missing tables at startup. Existing tables are not dropped or migrated.
Base.metadata.create_all(bind=engine)


def ensure_password_change_column():
    """Add the first-login flag to existing SQLite databases safely."""
    inspector = inspect(engine)
    if "users" in inspector.get_table_names():
        columns = {column["name"] for column in inspector.get_columns("users")}
        if "must_change_password" not in columns:
            with engine.begin() as connection:
                connection.execute(
                    text(
                        "ALTER TABLE users ADD COLUMN must_change_password BOOLEAN NOT NULL DEFAULT 0"
                    )
                )


ensure_password_change_column()

app = FastAPI(title="Agentic College Management System", version="1.1.0")
import os

allowed_origins = [
    origin.strip()
    for origin in os.getenv("CORS_ORIGINS", "").split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1):[0-9]+$",
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)
app.include_router(attendance_router)
# Test-data endpoints are deliberately not mounted in the application.
app.include_router(auth_router)
app.include_router(bootstrap_router)
app.include_router(student_router)
app.include_router(parent_router)
app.include_router(counsellor_router)
app.include_router(counselling_router)
app.include_router(message_router)
app.include_router(hod_router)
app.include_router(voice_message.router)
app.include_router(agent_router)
app.include_router(credit_progress_router)
app.include_router(roster_import_router)
app.include_router(counsellor_mapping_import_router)


@app.get("/")
def root():
    return {"message": "Agentic College Management API is running"}


@app.get("/health")
def health():
    return {"status": "healthy"}
