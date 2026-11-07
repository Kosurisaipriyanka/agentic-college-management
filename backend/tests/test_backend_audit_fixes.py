import asyncio
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
import os
from threading import Event, Lock
from time import sleep

os.environ.setdefault("JWT_SECRET_KEY", "test-secret-not-for-production")

import pandas as pd
import pytest
from fastapi import FastAPI, UploadFile
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.models.counsellor import Counsellor
from app.models.message import Message
from app.models.parent import Parent
from app.models.student import Student
from app.models.student_counsellor_assignment import StudentCounsellorAssignment
from app.models.user import User
from app.routes import (
    attendance,
    auth,
    counsellor as counsellor_dashboard,
    counsellor_mapping_import,
    message,
)
from app.utils import auth_utils


@pytest.fixture
def test_session_factory(monkeypatch):
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    factory = sessionmaker(bind=engine)
    monkeypatch.setattr(message, "SessionLocal", factory)
    monkeypatch.setattr(auth, "SessionLocal", factory)
    monkeypatch.setattr(auth_utils, "SessionLocal", factory)
    monkeypatch.setattr(counsellor_dashboard, "SessionLocal", factory)
    monkeypatch.setattr(counsellor_mapping_import, "SessionLocal", factory)
    yield factory
    engine.dispose()


def _create_messaging_accounts(session):
    hod_user = User(
        user_id="HOD100",
        name="Test HOD",
        password_hash="hash",
        role="hod",
    )
    student_user = User(
        user_id="STUDENT100",
        name="Test Student",
        password_hash="hash",
        role="student",
    )
    parent_user = User(
        user_id="PARENT100",
        name="Test Parent",
        password_hash="hash",
        role="parent",
    )
    session.add_all([hod_user, student_user, parent_user])
    session.flush()

    student = Student(
        user_id=student_user.id,
        student_id="STUDENT100",
        department="Internet of Things",
        year=1,
    )
    counsellor = Counsellor(user_id=hod_user.id, department="Internet of Things")
    session.add_all([student, counsellor])
    session.flush()
    session.add(Parent(user_id=parent_user.id, student_id=student.id))
    session.add(
        StudentCounsellorAssignment(
            student_id=student.id,
            counsellor_id=counsellor.id,
        )
    )
    session.commit()
    return hod_user, parent_user


def test_login_returns_both_roles_for_hod_with_counsellor_profile(
    test_session_factory,
):
    session = test_session_factory()
    user = User(
        user_id="HOD100",
        name="Test HOD",
        password_hash=auth.pwd_context.hash("test-password"),
        role="hod",
    )
    session.add(user)
    session.flush()
    session.add(Counsellor(user_id=user.id, department="Internet of Things"))
    session.commit()
    session.close()

    response = auth.login(
        auth.LoginRequest(user_id="HOD100", password="test-password")
    )

    assert response["role"] == "hod"
    assert response["roles"] == ["hod", "counsellor"]


def test_dual_role_hod_counsellor_can_use_text_message_endpoints(test_session_factory):
    session = test_session_factory()
    hod_user, parent_user = _create_messaging_accounts(session)
    session.add(
        Message(
            sender_id=parent_user.id,
            receiver_id=hod_user.id,
            message="Hello",
            status="SENT",
        )
    )
    session.commit()
    session.close()

    identity = {
        "user_id": "HOD100",
        "role": "hod",
        "roles": ["hod", "counsellor"],
        "must_change_password": False,
    }
    app = FastAPI()
    app.include_router(message.router)
    app.dependency_overrides[message.get_current_user] = lambda: identity

    with TestClient(app) as client:
        received = client.get("/messages/received")
        conversation = client.get("/messages/conversation/PARENT100")
        sent = client.post(
            "/messages/send",
            json={"receiver_user_id": "PARENT100", "message": "Thanks"},
        )

    assert received.status_code == 200
    assert received.json()["total_messages"] == 1
    assert conversation.status_code == 200
    assert conversation.json()["total_messages"] == 1
    assert sent.status_code == 200


@pytest.mark.parametrize(
    ("method", "path", "payload"),
    [
        ("get", "/messages/received", None),
        ("get", "/messages/conversation/PARENT100", None),
        (
            "post",
            "/messages/send",
            {"receiver_user_id": "PARENT100", "message": "Hello"},
        ),
    ],
)
def test_hod_without_counsellor_role_cannot_use_text_message_endpoints(
    test_session_factory, method, path, payload
):
    session = test_session_factory()
    session.add(
        User(
            user_id="HOD100",
            name="Test HOD",
            password_hash="hash",
            role="hod",
        )
    )
    session.commit()
    session.close()

    app = FastAPI()
    app.include_router(message.router)
    app.dependency_overrides[message.get_current_user] = lambda: {
        "user_id": "HOD100",
        "role": "hod",
        "roles": ["hod", "counsellor"],
        "must_change_password": False,
    }

    with TestClient(app) as client:
        response = getattr(client, method)(path, json=payload) if payload else getattr(client, method)(path)

    assert response.status_code == 403


def test_counsellor_dashboard_uses_login_id_for_duplicate_display_names(
    test_session_factory,
):
    session = test_session_factory()
    primary_user = User(
        user_id="8231",
        name="Dr. P Eswar",
        password_hash="hash",
        role="counsellor",
    )
    duplicate_user = User(
        user_id="peswar@kluniversity.in",
        name="Dr. P Eswar",
        password_hash="hash",
        role="counsellor",
    )
    student_user = User(
        user_id="STUDENT2300100008",
        name="Assigned Student",
        password_hash="hash",
        role="student",
    )
    session.add_all([primary_user, duplicate_user, student_user])
    session.flush()

    primary_profile = Counsellor(
        user_id=primary_user.id,
        department="Internet of Things",
    )
    duplicate_profile = Counsellor(
        user_id=duplicate_user.id,
        department="Internet of Things",
    )
    student = Student(
        user_id=student_user.id,
        student_id="2300100008",
        department="Internet of Things",
        year=1,
    )
    session.add_all([primary_profile, duplicate_profile, student])
    session.flush()
    session.add(
        StudentCounsellorAssignment(
            student_id=student.id,
            counsellor_id=primary_profile.id,
        )
    )
    session.commit()
    session.close()

    primary_dashboard = counsellor_dashboard.counsellor_dashboard(
        current_user={"user_id": "8231", "role": "counsellor"}
    )
    duplicate_dashboard = counsellor_dashboard.counsellor_dashboard(
        current_user={
            "user_id": "peswar@kluniversity.in",
            "role": "counsellor",
        }
    )

    assert primary_dashboard["total_students"] == 1
    assert [item["student_id"] for item in primary_dashboard["students"]] == [
        "2300100008"
    ]
    assert duplicate_dashboard["total_students"] == 0
    assert duplicate_dashboard["students"] == []


@pytest.mark.parametrize(
    ("employee_id", "conflicting_role"),
    [
        ("12x4", None),
        ("1234", "student"),
    ],
)
def test_invalid_mapping_preserves_existing_counsellor_assignment(
    test_session_factory, monkeypatch, employee_id, conflicting_role
):
    session = test_session_factory()
    student_user = User(
        user_id="STUDENT200",
        name="Test Student",
        password_hash="hash",
        role="student",
    )
    counsellor_user = User(
        user_id="9999",
        name="Test Counsellor",
        password_hash="hash",
        role="counsellor",
    )
    session.add_all([student_user, counsellor_user])
    if conflicting_role:
        session.add(
            User(
                user_id=employee_id,
                name="Conflicting Account",
                password_hash="hash",
                role=conflicting_role,
            )
        )
    session.flush()
    student = Student(
        user_id=student_user.id,
        student_id="STUDENT200",
        department="Internet of Things",
        year=1,
    )
    counsellor = Counsellor(
        user_id=counsellor_user.id,
        department="Internet of Things",
    )
    session.add_all([student, counsellor])
    session.flush()
    session.add(
        StudentCounsellorAssignment(
            student_id=student.id,
            counsellor_id=counsellor.id,
        )
    )
    session.commit()
    student_database_id = student.id
    counsellor_database_id = counsellor.id
    session.close()

    monkeypatch.setattr(
        counsellor_mapping_import.pd,
        "read_excel",
        lambda *_args, **_kwargs: {
            "Student_Counsellor_Map": pd.DataFrame(
                [
                    {
                        "student_id": "STUDENT200",
                        "counsellor_name": "Test Counsellor",
                        "counsellor_employee_id": employee_id,
                    }
                ]
            )
        },
    )
    preview = asyncio.run(
        counsellor_mapping_import.preview_counsellor_mapping(
            UploadFile(filename="mapping.xlsx", file=BytesIO(b"workbook")),
            current_user={"user_id": "HOD100", "role": "hod", "roles": ["hod"]},
        )
    )

    session = test_session_factory()
    assignment = (
        session.query(StudentCounsellorAssignment)
        .filter(StudentCounsellorAssignment.student_id == student_database_id)
        .first()
    )
    assert assignment is not None
    assert preview["plan"]["removed_assignments"] == []
    assert preview["plan"]["unresolved"][0]["assignment_preserved"] is True
    session.close()

    result = asyncio.run(
        counsellor_mapping_import.import_counsellor_mapping(
            UploadFile(filename="mapping.xlsx", file=BytesIO(b"workbook")),
            confirmation_token=preview["confirmation_token"],
            current_user={"user_id": "HOD100", "role": "hod", "roles": ["hod"]},
        )
    )

    session = test_session_factory()
    assignment = (
        session.query(StudentCounsellorAssignment)
        .filter(StudentCounsellorAssignment.student_id == student_database_id)
        .first()
    )
    assert assignment is not None
    assert assignment.counsellor_id == counsellor_database_id
    assert session.query(Student).filter(Student.id == student_database_id).first()
    session.close()
    assert result["unresolved_count"] == 1
    assert result["removed_assignments"] == 0


def test_preview_is_read_only_and_confirmed_import_creates_account_and_assignment(
    test_session_factory, monkeypatch
):
    session = test_session_factory()
    student_user = User(
        user_id="STUDENT300",
        name="Test Student",
        password_hash="hash",
        role="student",
    )
    session.add(student_user)
    session.flush()
    student = Student(
        user_id=student_user.id,
        student_id="STUDENT300",
        department="Internet of Things",
        year=1,
    )
    session.add(student)
    session.commit()
    student_id = student.id
    session.close()

    monkeypatch.setattr(
        counsellor_mapping_import.pd,
        "read_excel",
        lambda *_args, **_kwargs: {
            "Student_Counsellor_Map": pd.DataFrame(
                [
                    {
                        "student_id": "STUDENT300",
                        "counsellor_name": "New Counsellor",
                        "counsellor_employee_id": "2468",
                    }
                ]
            )
        },
    )

    preview = asyncio.run(
        counsellor_mapping_import.preview_counsellor_mapping(
            UploadFile(filename="mapping.xlsx", file=BytesIO(b"workbook")),
            current_user={"user_id": "HOD100", "role": "hod", "roles": ["hod"]},
        )
    )

    session = test_session_factory()
    assert session.query(User).filter(User.user_id == "2468").first() is None
    assert (
        session.query(StudentCounsellorAssignment)
        .filter(StudentCounsellorAssignment.student_id == student_id)
        .first()
        is None
    )
    session.close()
    assert preview["plan"]["account_changes"] == [
        {
            "action": "create_account",
            "user_id": "2468",
            "name": "New Counsellor",
        }
    ]
    assert len(preview["plan"]["new_assignments"]) == 1
    assert "temporary_password" not in repr(preview["plan"])

    result = asyncio.run(
        counsellor_mapping_import.import_counsellor_mapping(
            UploadFile(filename="mapping.xlsx", file=BytesIO(b"workbook")),
            confirmation_token=preview["confirmation_token"],
            current_user={"user_id": "HOD100", "role": "hod", "roles": ["hod"]},
        )
    )

    session = test_session_factory()
    new_user = session.query(User).filter(User.user_id == "2468").first()
    assert new_user is not None
    assert (
        session.query(StudentCounsellorAssignment)
        .filter(StudentCounsellorAssignment.student_id == student_id)
        .first()
        is not None
    )
    session.close()
    assert result["created_assignments"] == 1
    assert len(result["new_account_credentials"]) == 1


def test_blank_employee_id_removal_requires_confirmation(
    test_session_factory, monkeypatch
):
    session = test_session_factory()
    student_user = User(
        user_id="STUDENT400",
        name="Test Student",
        password_hash="hash",
        role="student",
    )
    counsellor_user = User(
        user_id="9876",
        name="Test Counsellor",
        password_hash="hash",
        role="counsellor",
    )
    session.add_all([student_user, counsellor_user])
    session.flush()
    student = Student(
        user_id=student_user.id,
        student_id="STUDENT400",
        department="Internet of Things",
        year=1,
    )
    counsellor = Counsellor(
        user_id=counsellor_user.id,
        department="Internet of Things",
    )
    session.add_all([student, counsellor])
    session.flush()
    assignment = StudentCounsellorAssignment(
        student_id=student.id,
        counsellor_id=counsellor.id,
    )
    session.add(assignment)
    session.commit()
    student_id = student.id
    session.close()

    monkeypatch.setattr(
        counsellor_mapping_import.pd,
        "read_excel",
        lambda *_args, **_kwargs: {
            "Student_Counsellor_Map": pd.DataFrame(
                [
                    {
                        "student_id": "STUDENT400",
                        "counsellor_name": "Test Counsellor",
                        "counsellor_employee_id": "",
                    }
                ]
            )
        },
    )
    preview = asyncio.run(
        counsellor_mapping_import.preview_counsellor_mapping(
            UploadFile(filename="mapping.xlsx", file=BytesIO(b"workbook")),
            current_user={"user_id": "HOD100", "role": "hod", "roles": ["hod"]},
        )
    )
    assert len(preview["plan"]["removed_assignments"]) == 1

    session = test_session_factory()
    assert (
        session.query(StudentCounsellorAssignment)
        .filter(StudentCounsellorAssignment.student_id == student_id)
        .first()
        is not None
    )
    session.close()

    result = asyncio.run(
        counsellor_mapping_import.import_counsellor_mapping(
            UploadFile(filename="mapping.xlsx", file=BytesIO(b"workbook")),
            confirmation_token=preview["confirmation_token"],
            current_user={"user_id": "HOD100", "role": "hod", "roles": ["hod"]},
        )
    )
    session = test_session_factory()
    assert (
        session.query(StudentCounsellorAssignment)
        .filter(StudentCounsellorAssignment.student_id == student_id)
        .first()
        is None
    )
    session.close()
    assert result["removed_assignments"] == 1


def test_confirmed_mapping_updates_existing_assignment(
    test_session_factory, monkeypatch
):
    session = test_session_factory()
    student_user = User(
        user_id="STUDENT450",
        name="Test Student",
        password_hash="hash",
        role="student",
    )
    old_counsellor_user = User(
        user_id="9450",
        name="Old Counsellor",
        password_hash="hash",
        role="counsellor",
    )
    new_counsellor_user = User(
        user_id="9451",
        name="New Counsellor",
        password_hash="hash",
        role="counsellor",
    )
    session.add_all([student_user, old_counsellor_user, new_counsellor_user])
    session.flush()
    student = Student(
        user_id=student_user.id,
        student_id="STUDENT450",
        department="Internet of Things",
        year=1,
    )
    old_counsellor = Counsellor(
        user_id=old_counsellor_user.id,
        department="Internet of Things",
    )
    new_counsellor = Counsellor(
        user_id=new_counsellor_user.id,
        department="Internet of Things",
    )
    session.add_all([student, old_counsellor, new_counsellor])
    session.flush()
    assignment = StudentCounsellorAssignment(
        student_id=student.id,
        counsellor_id=old_counsellor.id,
    )
    session.add(assignment)
    session.commit()
    student_id = student.id
    new_counsellor_id = new_counsellor.id
    session.close()
    monkeypatch.setattr(
        counsellor_mapping_import.pd,
        "read_excel",
        lambda *_args, **_kwargs: {
            "Student_Counsellor_Map": pd.DataFrame(
                [
                    {
                        "student_id": "STUDENT450",
                        "counsellor_name": "New Counsellor",
                        "counsellor_employee_id": "9451",
                    }
                ]
            )
        },
    )
    preview = asyncio.run(
        counsellor_mapping_import.preview_counsellor_mapping(
            UploadFile(filename="mapping.xlsx", file=BytesIO(b"workbook")),
            current_user={"user_id": "HOD100", "role": "hod", "roles": ["hod"]},
        )
    )
    assert len(preview["plan"]["updated_assignments"]) == 1

    result = asyncio.run(
        counsellor_mapping_import.import_counsellor_mapping(
            UploadFile(filename="mapping.xlsx", file=BytesIO(b"workbook")),
            confirmation_token=preview["confirmation_token"],
            current_user={"user_id": "HOD100", "role": "hod", "roles": ["hod"]},
        )
    )

    session = test_session_factory()
    updated_assignment = (
        session.query(StudentCounsellorAssignment)
        .filter(StudentCounsellorAssignment.student_id == student_id)
        .first()
    )
    assert updated_assignment.counsellor_id == new_counsellor_id
    session.close()
    assert result["updated_assignments"] == 1


def test_mapping_confirmation_is_bound_to_previewing_hod_and_workbook(
    test_session_factory, monkeypatch
):
    session = test_session_factory()
    student_user = User(
        user_id="STUDENT500",
        name="Test Student",
        password_hash="hash",
        role="student",
    )
    session.add(student_user)
    session.flush()
    session.add(
        Student(
            user_id=student_user.id,
            student_id="STUDENT500",
            department="Internet of Things",
            year=1,
        )
    )
    session.commit()
    session.close()
    monkeypatch.setattr(
        counsellor_mapping_import.pd,
        "read_excel",
        lambda *_args, **_kwargs: {
            "Student_Counsellor_Map": pd.DataFrame(
                [
                    {
                        "student_id": "STUDENT500",
                        "counsellor_name": "New Counsellor",
                        "counsellor_employee_id": "2469",
                    }
                ]
            )
        },
    )
    preview = asyncio.run(
        counsellor_mapping_import.preview_counsellor_mapping(
            UploadFile(filename="mapping.xlsx", file=BytesIO(b"workbook")),
            current_user={"user_id": "HOD100", "role": "hod", "roles": ["hod"]},
        )
    )

    with pytest.raises(Exception) as wrong_hod:
        asyncio.run(
            counsellor_mapping_import.import_counsellor_mapping(
                UploadFile(filename="mapping.xlsx", file=BytesIO(b"workbook")),
                confirmation_token=preview["confirmation_token"],
                current_user={"user_id": "HOD200", "role": "hod", "roles": ["hod"]},
            )
        )
    assert getattr(wrong_hod.value, "status_code", None) == 403

    with pytest.raises(Exception) as different_workbook:
        asyncio.run(
            counsellor_mapping_import.import_counsellor_mapping(
                UploadFile(filename="mapping.xlsx", file=BytesIO(b"other workbook")),
                confirmation_token=preview["confirmation_token"],
                current_user={"user_id": "HOD100", "role": "hod", "roles": ["hod"]},
            )
        )
    assert getattr(different_workbook.value, "status_code", None) == 409


def test_mapping_confirmation_rejects_expired_token(
    test_session_factory, monkeypatch
):
    from datetime import datetime, timedelta, timezone

    from jose import jwt

    monkeypatch.setattr(
        counsellor_mapping_import.pd,
        "read_excel",
        lambda *_args, **_kwargs: {
            "Student_Counsellor_Map": pd.DataFrame(
                [
                    {
                        "student_id": "STUDENT500",
                        "counsellor_name": "New Counsellor",
                        "counsellor_employee_id": "2469",
                    }
                ]
            )
        },
    )
    preview = asyncio.run(
        counsellor_mapping_import.preview_counsellor_mapping(
            UploadFile(filename="mapping.xlsx", file=BytesIO(b"workbook")),
            current_user={"user_id": "HOD100", "role": "hod", "roles": ["hod"]},
        )
    )
    claims = jwt.decode(
        preview["confirmation_token"],
        counsellor_mapping_import.SECRET_KEY,
        algorithms=[counsellor_mapping_import.ALGORITHM],
        options={"verify_exp": False},
    )
    claims["exp"] = int(
        (datetime.now(timezone.utc) - timedelta(seconds=1)).timestamp()
    )
    expired_token = jwt.encode(
        claims,
        counsellor_mapping_import.SECRET_KEY,
        algorithm=counsellor_mapping_import.ALGORITHM,
    )

    with pytest.raises(Exception) as failure:
        asyncio.run(
            counsellor_mapping_import.import_counsellor_mapping(
                UploadFile(filename="mapping.xlsx", file=BytesIO(b"workbook")),
                confirmation_token=expired_token,
                current_user={"user_id": "HOD100", "role": "hod", "roles": ["hod"]},
            )
        )
    assert getattr(failure.value, "status_code", None) == 400


def test_mapping_confirmation_token_cannot_be_reused(
    test_session_factory, monkeypatch
):
    session = test_session_factory()
    student_user = User(
        user_id="STUDENT520",
        name="Test Student",
        password_hash="hash",
        role="student",
    )
    counsellor_user = User(
        user_id="9520",
        name="Existing Counsellor",
        password_hash="hash",
        role="counsellor",
    )
    session.add_all([student_user, counsellor_user])
    session.flush()
    student = Student(
        user_id=student_user.id,
        student_id="STUDENT520",
        department="Internet of Things",
        year=1,
    )
    counsellor = Counsellor(
        user_id=counsellor_user.id,
        department="Internet of Things",
    )
    session.add_all([student, counsellor])
    session.flush()
    session.add(
        StudentCounsellorAssignment(
            student_id=student.id,
            counsellor_id=counsellor.id,
        )
    )
    session.commit()
    session.close()
    monkeypatch.setattr(
        counsellor_mapping_import.pd,
        "read_excel",
        lambda *_args, **_kwargs: {
            "Student_Counsellor_Map": pd.DataFrame(
                [
                    {
                        "student_id": "STUDENT520",
                        "counsellor_name": "Existing Counsellor",
                        "counsellor_employee_id": "9520",
                    }
                ]
            )
        },
    )
    preview = asyncio.run(
        counsellor_mapping_import.preview_counsellor_mapping(
            UploadFile(filename="mapping.xlsx", file=BytesIO(b"workbook")),
            current_user={"user_id": "HOD100", "role": "hod", "roles": ["hod"]},
        )
    )

    def apply():
        return asyncio.run(
            counsellor_mapping_import.import_counsellor_mapping(
                UploadFile(filename="mapping.xlsx", file=BytesIO(b"workbook")),
                confirmation_token=preview["confirmation_token"],
                current_user={"user_id": "HOD100", "role": "hod", "roles": ["hod"]},
            )
        )

    apply()
    with pytest.raises(Exception) as failure:
        apply()
    assert getattr(failure.value, "status_code", None) == 409


def test_simultaneous_mapping_imports_cannot_reuse_confirmation_token(
    tmp_path, monkeypatch
):
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    engine = create_engine(
        f"sqlite:///{tmp_path / 'mapping-concurrency.db'}",
        connect_args={"check_same_thread": False, "timeout": 30},
    )
    Base.metadata.create_all(bind=engine)
    factory = sessionmaker(bind=engine)
    monkeypatch.setattr(counsellor_mapping_import, "SessionLocal", factory)

    session = factory()
    student_user = User(
        user_id="STUDENT530",
        name="Test Student",
        password_hash="hash",
        role="student",
    )
    session.add(student_user)
    session.flush()
    session.add(
        Student(
            user_id=student_user.id,
            student_id="STUDENT530",
            department="Internet of Things",
            year=1,
        )
    )
    session.commit()
    session.close()
    monkeypatch.setattr(
        counsellor_mapping_import.pd,
        "read_excel",
        lambda *_args, **_kwargs: {
            "Student_Counsellor_Map": pd.DataFrame(
                [
                    {
                        "student_id": "STUDENT530",
                        "counsellor_name": "New Counsellor",
                        "counsellor_employee_id": "2530",
                    }
                ]
            )
        },
    )
    preview = asyncio.run(
        counsellor_mapping_import.preview_counsellor_mapping(
            UploadFile(filename="mapping.xlsx", file=BytesIO(b"workbook")),
            current_user={"user_id": "HOD100", "role": "hod", "roles": ["hod"]},
        )
    )

    apply_entered = Event()
    release_first_apply = Event()
    second_token_validated = Event()
    validation_lock = Lock()
    validation_count = 0
    original_decode = counsellor_mapping_import._decode_confirmation_token
    original_apply = counsellor_mapping_import._apply_import_plan

    def track_token_validation(token, current_user):
        nonlocal validation_count
        claims = original_decode(token, current_user)
        with validation_lock:
            validation_count += 1
            if validation_count == 2:
                second_token_validated.set()
        return claims

    def pause_first_apply(db, plan):
        if not apply_entered.is_set():
            apply_entered.set()
            if not release_first_apply.wait(timeout=10):
                raise TimeoutError("Timed out waiting for concurrent request")
        return original_apply(db, plan)

    monkeypatch.setattr(
        counsellor_mapping_import,
        "_decode_confirmation_token",
        track_token_validation,
    )
    monkeypatch.setattr(
        counsellor_mapping_import,
        "_apply_import_plan",
        pause_first_apply,
    )

    def apply():
        try:
            return asyncio.run(
                counsellor_mapping_import.import_counsellor_mapping(
                    UploadFile(filename="mapping.xlsx", file=BytesIO(b"workbook")),
                    confirmation_token=preview["confirmation_token"],
                    current_user={"user_id": "HOD100", "role": "hod", "roles": ["hod"]},
                )
            )
        except Exception as exc:
            return exc

    try:
        with ThreadPoolExecutor(max_workers=2) as executor:
            first = executor.submit(apply)
            assert apply_entered.wait(timeout=10)
            second = executor.submit(apply)
            assert second_token_validated.wait(timeout=10)
            sleep(0.1)
            release_first_apply.set()
            results = [first.result(timeout=30), second.result(timeout=30)]
        successes = [result for result in results if isinstance(result, dict)]
        failures = [result for result in results if not isinstance(result, dict)]
        assert len(successes) == 1
        assert len(failures) == 1
        assert getattr(failures[0], "status_code", None) == 409
    finally:
        release_first_apply.set()
        engine.dispose()


def test_mapping_confirmation_rejects_stale_database_plan(
    test_session_factory, monkeypatch
):
    session = test_session_factory()
    student_user = User(
        user_id="STUDENT510",
        name="Test Student",
        password_hash="hash",
        role="student",
    )
    counsellor_user = User(
        user_id="9510",
        name="Existing Counsellor",
        password_hash="hash",
        role="counsellor",
    )
    session.add_all([student_user, counsellor_user])
    session.flush()
    student = Student(
        user_id=student_user.id,
        student_id="STUDENT510",
        department="Internet of Things",
        year=1,
    )
    counsellor = Counsellor(
        user_id=counsellor_user.id,
        department="Internet of Things",
    )
    session.add_all([student, counsellor])
    session.flush()
    student_id = student.id
    counsellor_id = counsellor.id
    session.commit()
    session.close()
    monkeypatch.setattr(
        counsellor_mapping_import.pd,
        "read_excel",
        lambda *_args, **_kwargs: {
            "Student_Counsellor_Map": pd.DataFrame(
                [
                    {
                        "student_id": "STUDENT510",
                        "counsellor_name": "Existing Counsellor",
                        "counsellor_employee_id": "9510",
                    }
                ]
            )
        },
    )
    preview = asyncio.run(
        counsellor_mapping_import.preview_counsellor_mapping(
            UploadFile(filename="mapping.xlsx", file=BytesIO(b"workbook")),
            current_user={"user_id": "HOD100", "role": "hod", "roles": ["hod"]},
        )
    )
    session = test_session_factory()
    session.add(
        StudentCounsellorAssignment(
            student_id=student_id,
            counsellor_id=counsellor_id,
        )
    )
    session.commit()
    session.close()

    with pytest.raises(Exception) as failure:
        asyncio.run(
            counsellor_mapping_import.import_counsellor_mapping(
                UploadFile(filename="mapping.xlsx", file=BytesIO(b"workbook")),
                confirmation_token=preview["confirmation_token"],
                current_user={"user_id": "HOD100", "role": "hod", "roles": ["hod"]},
            )
        )
    assert getattr(failure.value, "status_code", None) == 409


def test_mapping_import_rolls_back_all_changes_on_failure(
    test_session_factory, monkeypatch
):
    session = test_session_factory()
    rows = []
    for student_id, employee_id in (
        ("STUDENT600", "2601"),
        ("STUDENT601", "2602"),
    ):
        student_user = User(
            user_id=student_id,
            name="Test Student",
            password_hash="hash",
            role="student",
        )
        session.add(student_user)
        session.flush()
        session.add(
            Student(
                user_id=student_user.id,
                student_id=student_id,
                department="Internet of Things",
                year=1,
            )
        )
        rows.append(
            {
                "student_id": student_id,
                "counsellor_name": f"Counsellor {employee_id}",
                "counsellor_employee_id": employee_id,
            }
        )
    session.commit()
    session.close()
    monkeypatch.setattr(
        counsellor_mapping_import.pd,
        "read_excel",
        lambda *_args, **_kwargs: {
            "Student_Counsellor_Map": pd.DataFrame(rows)
        },
    )
    preview = asyncio.run(
        counsellor_mapping_import.preview_counsellor_mapping(
            UploadFile(filename="mapping.xlsx", file=BytesIO(b"workbook")),
            current_user={"user_id": "HOD100", "role": "hod", "roles": ["hod"]},
        )
    )
    apply_plan = counsellor_mapping_import._apply_import_plan

    def apply_then_fail(db, plan):
        apply_plan(db, plan)
        raise RuntimeError("simulated failure after applying the plan")

    monkeypatch.setattr(
        counsellor_mapping_import,
        "_apply_import_plan",
        apply_then_fail,
    )
    with pytest.raises(Exception) as failure:
        asyncio.run(
            counsellor_mapping_import.import_counsellor_mapping(
                UploadFile(filename="mapping.xlsx", file=BytesIO(b"workbook")),
                confirmation_token=preview["confirmation_token"],
                current_user={"user_id": "HOD100", "role": "hod", "roles": ["hod"]},
            )
        )
    assert getattr(failure.value, "status_code", None) == 500

    session = test_session_factory()
    assert (
        session.query(User)
        .filter(User.user_id.in_(["2601", "2602"]))
        .count()
        == 0
    )
    assert session.query(StudentCounsellorAssignment).count() == 0
    session.close()

    monkeypatch.setattr(
        counsellor_mapping_import,
        "_apply_import_plan",
        apply_plan,
    )
    result = asyncio.run(
        counsellor_mapping_import.import_counsellor_mapping(
            UploadFile(filename="mapping.xlsx", file=BytesIO(b"workbook")),
            confirmation_token=preview["confirmation_token"],
            current_user={"user_id": "HOD100", "role": "hod", "roles": ["hod"]},
        )
    )
    assert result["created_assignments"] == 2
    session = test_session_factory()
    assert (
        session.query(User)
        .filter(User.user_id.in_(["2601", "2602"]))
        .count()
        == 2
    )
    assert session.query(StudentCounsellorAssignment).count() == 2
    session.close()


@pytest.mark.parametrize(
    ("percentage", "attended", "conducted", "valid"),
    [
        (75.0, 3, 4, True),
        (33.33, 1, 3, True),
        (33.34, 1, 3, False),
        (0.0, 0, 0, True),
        (1.0, 0, 0, False),
    ],
)
def test_attendance_percentage_matches_counts_and_two_decimal_rounding(
    percentage, attended, conducted, valid
):
    if valid:
        attendance.validate_attendance_percentage(
            percentage,
            attended,
            conducted,
        )
    else:
        with pytest.raises(ValueError, match="match attended/conducted counts"):
            attendance.validate_attendance_percentage(
                percentage,
                attended,
                conducted,
            )


@pytest.mark.parametrize(
    "password",
    [
        "a" * 73,
        "é" * 37,
    ],
)
def test_password_schemas_reject_values_over_bcrypt_byte_limit(password):
    with pytest.raises(ValidationError, match="72 UTF-8 bytes"):
        auth.LoginRequest(user_id="TEST100", password=password)
    with pytest.raises(ValidationError, match="72 UTF-8 bytes"):
        auth.ChangePasswordRequest(current_password="safe-current", new_password=password)


def test_password_schema_accepts_exactly_72_utf8_bytes():
    assert len(auth.LoginRequest(user_id="TEST100", password="é" * 36).password.encode("utf-8")) == 72


def test_change_password_rejects_overlong_current_password():
    with pytest.raises(ValidationError, match="72 UTF-8 bytes"):
        auth.ChangePasswordRequest(
            current_password="é" * 37,
            new_password="new-password-123",
        )


def test_password_validation_is_returned_as_request_validation_error():
    app = FastAPI()
    app.include_router(auth.router)
    with TestClient(app) as client:
        response = client.post(
            "/auth/login",
            json={"user_id": "TEST100", "password": "a" * 73},
        )
    assert response.status_code == 422


def test_hod_account_provisioning_enforces_bcrypt_byte_limit():
    from app.routes.hod import ProvisionAccountRequest

    with pytest.raises(ValidationError, match="72 UTF-8 bytes"):
        ProvisionAccountRequest(
            role="student",
            user_id="STUDENT100",
            name="Test Student",
            password="é" * 37,
            registration_number="STUDENT100",
        )


def test_password_change_invalidates_previously_issued_jwt(test_session_factory):
    from fastapi.security import HTTPAuthorizationCredentials

    session = test_session_factory()
    user = User(
        user_id="PASSWORD100",
        name="Test User",
        password_hash=auth.pwd_context.hash("old-password"),
        role="student",
    )
    session.add(user)
    session.commit()
    session.close()

    auth_user = auth.login(auth.LoginRequest(user_id="PASSWORD100", password="old-password"))
    old_token = auth_user["access_token"]
    credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials=old_token)
    authenticated_user = auth.get_authenticated_user(credentials=credentials)

    auth.change_password(
        auth.ChangePasswordRequest(
            current_password="old-password",
            new_password="new-password-123",
        ),
        current_user=authenticated_user,
    )

    with pytest.raises(Exception) as exc_info:
        auth.get_authenticated_user(credentials=credentials)
    assert getattr(exc_info.value, "status_code", None) == 401

    refreshed = auth.login(
        auth.LoginRequest(user_id="PASSWORD100", password="new-password-123")
    )
    refreshed_credentials = HTTPAuthorizationCredentials(
        scheme="Bearer",
        credentials=refreshed["access_token"],
    )
    assert auth.get_authenticated_user(credentials=refreshed_credentials)["user_id"] == "PASSWORD100"


@pytest.mark.parametrize("claim_state", ["missing", "tampered"])
def test_jwt_with_missing_or_tampered_password_version_claim_is_rejected(
    test_session_factory, claim_state
):
    from fastapi.security import HTTPAuthorizationCredentials

    session = test_session_factory()
    user = User(
        user_id="PASSWORD101",
        name="Test User",
        password_hash=auth.pwd_context.hash("test-password"),
        role="student",
    )
    session.add(user)
    session.commit()
    session.close()

    login_result = auth.login(
        auth.LoginRequest(user_id="PASSWORD101", password="test-password")
    )
    payload = auth.jwt.decode(
        login_result["access_token"],
        auth.SECRET_KEY,
        algorithms=[auth.ALGORITHM],
    )
    if claim_state == "missing":
        payload.pop("pwdv")
    else:
        payload["pwdv"] = "tampered"

    token = auth.jwt.encode(payload, auth.SECRET_KEY, algorithm=auth.ALGORITHM)
    credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)

    with pytest.raises(Exception) as exc_info:
        auth.get_authenticated_user(credentials=credentials)
    assert getattr(exc_info.value, "status_code", None) == 401
