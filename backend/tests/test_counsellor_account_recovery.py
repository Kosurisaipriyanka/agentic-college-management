import os

os.environ.setdefault("JWT_SECRET_KEY", "test-secret-not-for-production")

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.models.counsellor import Counsellor
from app.models.student import Student
from app.models.student_counsellor_assignment import StudentCounsellorAssignment
from app.models.user import User
from app.routes import auth, counsellor, hod
from app.utils import auth_utils


def test_hod_counsellor_password_recovery_requires_first_login_change(monkeypatch):
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    factory = sessionmaker(bind=engine)
    monkeypatch.setattr(hod, "SessionLocal", factory)
    monkeypatch.setattr(auth, "SessionLocal", factory)
    monkeypatch.setattr(auth_utils, "SessionLocal", factory)
    monkeypatch.setattr(counsellor, "SessionLocal", factory)

    session = factory()
    user = User(
        user_id="8231",
        name="Dr. P Eswar",
        password_hash=auth.pwd_context.hash("old-temporary-password"),
        role="counsellor",
        must_change_password=False,
    )
    session.add(user)
    session.flush()
    profile = Counsellor(user_id=user.id, department="Internet of Things")
    student_user = User(
        user_id="STUDENT_RECOVERY",
        name="Assigned Student",
        password_hash="test-hash",
        role="student",
    )
    session.add_all([profile, student_user])
    session.flush()
    student = Student(
        user_id=student_user.id,
        student_id="STUDENT_RECOVERY",
        department="Internet of Things",
        year=1,
    )
    session.add(student)
    session.flush()
    session.add(
        StudentCounsellorAssignment(
            student_id=student.id,
            counsellor_id=profile.id,
        )
    )
    session.commit()
    session.close()

    app = FastAPI()
    app.include_router(auth.router)
    app.include_router(counsellor.router)
    try:
        reset = hod.provision_account(
            hod.ProvisionAccountRequest(
                role="counsellor",
                user_id="8231",
                name="Dr. P Eswar",
                password="new-one-time-reset-secret",
                department="Internet of Things",
            ),
            current_user={"user_id": "HOD100", "role": "hod", "roles": ["hod"]},
        )
        assert reset["user_id"] == "8231"

        with TestClient(app) as client:
            login_response = client.post(
                "/auth/login",
                json={
                    "user_id": "8231",
                    "password": "new-one-time-reset-secret",
                },
            )
            assert login_response.status_code == 200
            login_result = login_response.json()
            assert login_result["must_change_password"] is True

            old_password = client.post(
                "/auth/login",
                json={
                    "user_id": "8231",
                    "password": "old-temporary-password",
                },
            )
            assert old_password.status_code == 401

            blocked_dashboard = client.get(
                "/counsellor/dashboard",
                headers={
                    "Authorization": f"Bearer {login_result['access_token']}"
                },
            )
            assert blocked_dashboard.status_code == 403
            assert blocked_dashboard.json()["detail"]["code"] == (
                "PASSWORD_CHANGE_REQUIRED"
            )

            password_change = client.post(
                "/auth/change-password",
                headers={
                    "Authorization": f"Bearer {login_result['access_token']}"
                },
                json={
                    "current_password": "new-one-time-reset-secret",
                    "new_password": "permanent-user-password",
                },
            )
            assert password_change.status_code == 200
            assert password_change.json()["must_change_password"] is False

            dashboard = client.get(
                "/counsellor/dashboard",
                headers={
                    "Authorization": (
                        f"Bearer {password_change.json()['access_token']}"
                    )
                },
            )
            assert dashboard.status_code == 200
            assert dashboard.json()["total_students"] == 1
            assert dashboard.json()["students"][0]["student_id"] == (
                "STUDENT_RECOVERY"
            )
    finally:
        engine.dispose()
