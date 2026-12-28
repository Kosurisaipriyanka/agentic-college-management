import os

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from app.database import Base, engine

from app.models.user import User
from app.models.student import Student
from app.models.parent import Parent
from app.models.counsellor import Counsellor
from app.models.attendance import Attendance
from app.routes.attendance import router as attendance_router
from app.routes.auth import router as auth_router
from app.routes.student import router as student_router
from app.routes.academic import router as academic_router
from app.routes.academic_import import router as academic_import_router
from app.routes.academic_courses import router as academic_courses_router
from app.routes.curriculum_mappings import router as curriculum_mappings_router
from app.routes.student_specializations import router as student_specializations_router
from app.routes.official_result_evidence import router as official_result_evidence_router
from app.routes.academic_reconciliation import router as academic_reconciliation_router
from app.routes.hod_academics import router as hod_academics_router
from app.routes.hod_academic_history import router as hod_academic_history_router
from app.routes.parent import router as parent_router
from app.routes.counsellor import router as counsellor_router
from app.routes.counsellor_attendance import router as counsellor_attendance_router
from app.routes.counselling import router as counselling_router
from app.routes.message import router as message_router
from app.routes.hod import router as hod_router
from app.routes.hod_attendance import router as hod_attendance_router
from app.routes import voice_message
from app.routes.agent_workflow import router as agent_router
from app.routes.credit_progress import router as credit_progress_router
from app.routes.roster_import import router as roster_import_router
from app.routes.counsellor_mapping_import import router as counsellor_mapping_import_router
from app.routes.master_import_preview import router as master_import_preview_router
from app.services import academic_category_service
from app.services.health_service import database_is_ready
from app.utils.deployment_config import parse_cors_origins
from app.utils.startup_config import should_auto_create_tables, validate_startup_schema_mode
import app.models

# Local development keeps legacy automatic table creation. Set AUTO_CREATE_TABLES=false in production
# and apply reviewed Alembic migrations explicitly before deploying schema changes.
auto_create_tables = should_auto_create_tables(os.getenv("AUTO_CREATE_TABLES"))
validate_startup_schema_mode(os.getenv("APP_ENV"), auto_create_tables)
if auto_create_tables:
    Base.metadata.create_all(bind=engine)

cors_origins = parse_cors_origins(os.getenv("CORS_ALLOWED_ORIGINS"))

app = FastAPI(
    title="Agentic College Management System",
    version="1.0.0"
)
if cors_origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
    )
app.include_router(attendance_router)
# Test-data endpoints are deliberately not mounted in the application.
app.include_router(auth_router)
app.include_router(student_router)
app.include_router(academic_router)
app.include_router(academic_import_router)
app.include_router(academic_courses_router)
app.include_router(curriculum_mappings_router)
app.include_router(student_specializations_router)
app.include_router(official_result_evidence_router)
app.include_router(academic_reconciliation_router)
app.include_router(hod_academics_router)
app.include_router(hod_academic_history_router)
app.include_router(parent_router)
app.include_router(counsellor_router)
app.include_router(counsellor_attendance_router)
app.include_router(counselling_router)
app.include_router(message_router)
app.include_router(hod_router)
app.include_router(hod_attendance_router)
app.include_router(voice_message.router)
app.include_router(agent_router)
app.include_router(credit_progress_router)
app.include_router(roster_import_router)
app.include_router(counsellor_mapping_import_router)
app.include_router(master_import_preview_router)


@app.get("/")
def root():
    return {"message": "Agentic College Management API is running"}


@app.get("/health/live")
def liveness():
    return {"status": "alive"}


@app.get("/health")
def health():
    if not database_is_ready(engine):
        raise HTTPException(status_code=503, detail="Database is not ready")
    return {"status": "healthy", "database": "connected"}
