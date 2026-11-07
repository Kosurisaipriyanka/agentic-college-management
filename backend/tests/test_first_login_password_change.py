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
from app.routes import auth, counsellor
from app.utils import auth_utils


def test_first_login_counsellor_must_change_password_before_dashboard(
    monkeypatch,
):
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    factory = sessionmaker(bind=engine)
    monkeypatch.setattr(auth, "SessionLocal", factory)
    monkeypatch.setattr(counsellor, "SessionLocal", factory)
    monkeypatch.setattr(auth_utils, "SessionLocal", factory)

    session = factory()
    user = User(
        user_id="FIRSTLOGIN100",
        name="First Login Counsellor",
        password_hash=auth.pwd_context.hash("temporary-password-1"),
        role="counsellor",
        must_change_password=True,
    )
    session.add(user)
    session.flush()
    profile = Counsellor(user_id=user.id, department="Internet of Things")
    student_user = User(
        user_id="FIRSTLOGINSTUDENT",
        name="Assigned Student",
        password_hash="hash",
        role="student",
    )
    session.add_all([profile, student_user])
    session.flush()
    student = Student(
        user_id=student_user.id,
        student_id="FIRSTLOGINSTUDENT",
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
        with TestClient(app) as client:
            login_response = client.post(
                "/auth/login",
                json={
                    "user_id": "FIRSTLOGIN100",
                    "password": "temporary-password-1",
                },
            )
            assert login_response.status_code == 200
            assert login_response.json()["must_change_password"] is True
            original_token = login_response.json()["access_token"]

            protected_dashboard_response = client.get(
                "/counsellor/dashboard",
                headers={"Authorization": f"Bearer {original_token}"},
            )
            assert protected_dashboard_response.status_code == 403
            assert protected_dashboard_response.json()["detail"]["code"] == (
                "PASSWORD_CHANGE_REQUIRED"
            )

            change_response = client.post(
                "/auth/change-password",
                headers={"Authorization": f"Bearer {original_token}"},
                json={
                    "current_password": "temporary-password-1",
                    "new_password": "new-first-login-password",
                },
            )
            assert change_response.status_code == 200
            changed = change_response.json()
            assert changed["must_change_password"] is False
            assert changed["token_type"] == "bearer"
            replacement_token = changed["access_token"]
            assert replacement_token != original_token

            dashboard_response = client.get(
                "/counsellor/dashboard",
                headers={"Authorization": f"Bearer {replacement_token}"},
            )
            assert dashboard_response.status_code == 200
            assert dashboard_response.json()["total_students"] == 1
            assert dashboard_response.json()["students"][0]["student_id"] == (
                "FIRSTLOGINSTUDENT"
            )

            profile_response = client.get(
                "/auth/me",
                headers={"Authorization": f"Bearer {replacement_token}"},
            )
            assert profile_response.status_code == 200

            old_token_response = client.get(
                "/auth/me",
                headers={"Authorization": f"Bearer {original_token}"},
            )
            assert old_token_response.status_code == 401

        session = factory()
        updated_user = session.query(User).filter(
            User.user_id == "FIRSTLOGIN100"
        ).one()
        assert updated_user.must_change_password is False
        assert auth.pwd_context.verify(
            "new-first-login-password",
            updated_user.password_hash,
        )
        session.close()
    finally:
        engine.dispose()
