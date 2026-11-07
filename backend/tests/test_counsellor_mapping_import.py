import asyncio
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from io import BytesIO
from threading import Event, Lock

import pandas as pd
import pytest
from fastapi import HTTPException, UploadFile
from jose import jwt
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.models.consumed_mapping_import_token import ConsumedMappingImportToken
from app.models.counsellor import Counsellor
from app.models.student import Student
from app.models.student_counsellor_assignment import StudentCounsellorAssignment
from app.models.user import User
from app.routes import counsellor_mapping_import


@pytest.fixture
def test_session_factory(monkeypatch):
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    factory = sessionmaker(bind=engine)
    monkeypatch.setattr(counsellor_mapping_import, "SessionLocal", factory)
    yield factory
    engine.dispose()


def _row(student_id, counsellor_name, employee_id):
    return {
        "student_id": student_id,
        "counsellor_name": counsellor_name,
        "counsellor_employee_id": employee_id,
    }


def _mock_workbook(monkeypatch, rows):
    monkeypatch.setattr(
        counsellor_mapping_import.pd,
        "read_excel",
        lambda *_args, **_kwargs: {
            "Student_Counsellor_Map": pd.DataFrame(rows)
        },
    )


def _hod(user_id="HOD100"):
    return {"user_id": user_id, "role": "hod", "roles": ["hod"]}


def _preview(rows, user=None):
    return asyncio.run(
        counsellor_mapping_import.preview_counsellor_mapping(
            UploadFile(filename="mapping.xlsx", file=BytesIO(b"workbook")),
            current_user=user or _hod(),
        )
    )


def _apply(token, user=None, workbook=b"workbook"):
    return asyncio.run(
        counsellor_mapping_import.import_counsellor_mapping(
            UploadFile(filename="mapping.xlsx", file=BytesIO(workbook)),
            confirmation_token=token,
            current_user=user or _hod(),
        )
    )


def _add_student(session, student_id):
    user = User(
        user_id=student_id,
        name="Test Student",
        password_hash="hash",
        role="student",
    )
    session.add(user)
    session.flush()
    student = Student(
        user_id=user.id,
        student_id=student_id,
        department="Internet of Things",
        year=1,
    )
    session.add(student)
    session.flush()
    return student


def _add_counsellor(session, user_id, name):
    user = User(
        user_id=user_id,
        name=name,
        password_hash="hash",
        role="counsellor",
    )
    session.add(user)
    session.flush()
    profile = Counsellor(
        user_id=user.id,
        department="Internet of Things",
    )
    session.add(profile)
    session.flush()
    return profile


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
    student = _add_student(session, "STUDENT200")
    counsellor = _add_counsellor(session, "9999", "Test Counsellor")
    session.add(
        StudentCounsellorAssignment(
            student_id=student.id,
            counsellor_id=counsellor.id,
        )
    )
    if conflicting_role:
        session.add(
            User(
                user_id=employee_id,
                name="Conflicting Account",
                password_hash="hash",
                role=conflicting_role,
            )
        )
    session.commit()
    student_id = student.id
    counsellor_id = counsellor.id
    session.close()
    _mock_workbook(
        monkeypatch,
        [_row("STUDENT200", "Test Counsellor", employee_id)],
    )

    preview = _preview([])
    session = test_session_factory()
    assignment = (
        session.query(StudentCounsellorAssignment)
        .filter(StudentCounsellorAssignment.student_id == student_id)
        .first()
    )
    assert assignment is not None
    assert assignment.counsellor_id == counsellor_id
    session.close()
    assert preview["plan"]["removed_assignments"] == []
    assert preview["plan"]["unresolved"][0]["assignment_preserved"] is True

    result = _apply(preview["confirmation_token"])
    session = test_session_factory()
    assignment = (
        session.query(StudentCounsellorAssignment)
        .filter(StudentCounsellorAssignment.student_id == student_id)
        .first()
    )
    assert assignment is not None
    assert assignment.counsellor_id == counsellor_id
    session.close()
    assert result["unresolved_count"] == 1
    assert result["removed_assignments"] == 0


def test_mapping_does_not_create_a_counsellor_profile_for_a_hod_account(
    test_session_factory, monkeypatch
):
    session = test_session_factory()
    _add_student(session, "STUDENT250")
    session.add(
        User(
            user_id="2462",
            name="Dr. P Satyanarayana",
            password_hash="hash",
            role="hod",
        )
    )
    session.commit()
    session.close()
    _mock_workbook(
        monkeypatch,
        [_row("STUDENT250", "Dr. P Satyanarayana", "2462")],
    )

    preview = _preview([])
    assert preview["plan"]["account_changes"] == []
    assert preview["plan"]["new_assignments"] == []
    assert preview["plan"]["unresolved"][0]["reason"] == (
        "Employee ID 2462 already belongs to role hod; "
        "no account or assignment was changed"
    )

    result = _apply(preview["confirmation_token"])
    session = test_session_factory()
    hod = session.query(User).filter(User.user_id == "2462").one()
    assert hod.role == "hod"
    assert session.query(Counsellor).filter(Counsellor.user_id == hod.id).count() == 0
    assert session.query(StudentCounsellorAssignment).count() == 0
    session.close()
    assert result["unresolved_count"] == 1


def test_mapping_rejects_a_hod_account_with_a_counsellor_profile(
    test_session_factory, monkeypatch
):
    session = test_session_factory()
    student = _add_student(session, "STUDENT251")
    hod = User(
        user_id="2463",
        name="Dual Role HOD",
        password_hash="hash",
        role="hod",
    )
    session.add(hod)
    session.flush()
    profile = Counsellor(
        user_id=hod.id,
        department="Internet of Things",
    )
    session.add(profile)
    session.commit()
    student_id = student.id
    profile_id = profile.id
    session.close()
    _mock_workbook(
        monkeypatch,
        [_row("STUDENT251", "Dual Role HOD", "2463")],
    )

    preview = _preview([])
    assert preview["plan"]["new_assignments"] == []
    assert preview["plan"]["unresolved"][0]["reason"] == (
        "Employee ID 2463 already belongs to role hod; "
        "no account or assignment was changed"
    )
    result = _apply(preview["confirmation_token"])

    session = test_session_factory()
    assert (
        session.query(StudentCounsellorAssignment)
        .filter(StudentCounsellorAssignment.student_id == student_id)
        .count()
        == 0
    )
    assert session.query(Counsellor).filter(Counsellor.id == profile_id).count() == 1
    assert session.query(User).filter(User.user_id == "2463").one().role == "hod"
    session.close()
    assert result["created_assignments"] == 0
    assert result["unresolved_count"] == 1


def test_preview_is_read_only_and_confirmed_import_creates_account_and_assignment(
    test_session_factory, monkeypatch
):
    session = test_session_factory()
    student = _add_student(session, "STUDENT300")
    session.commit()
    student_id = student.id
    session.close()
    _mock_workbook(
        monkeypatch,
        [_row("STUDENT300", "New Counsellor", "2468")],
    )

    preview = _preview([])

    session = test_session_factory()
    assert session.query(User).filter(User.user_id == "2468").first() is None
    assert (
        session.query(StudentCounsellorAssignment)
        .filter(StudentCounsellorAssignment.student_id == student_id)
        .first()
        is None
    )
    assert session.query(ConsumedMappingImportToken).count() == 0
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

    result = _apply(preview["confirmation_token"])
    session = test_session_factory()
    assert session.query(User).filter(User.user_id == "2468").first() is not None
    assert (
        session.query(StudentCounsellorAssignment)
        .filter(StudentCounsellorAssignment.student_id == student_id)
        .first()
        is not None
    )
    assert session.query(ConsumedMappingImportToken).count() == 1
    session.close()
    assert result["created_assignments"] == 1
    assert len(result["new_account_credentials"]) == 1


def test_blank_employee_id_removal_requires_confirmation(
    test_session_factory, monkeypatch
):
    session = test_session_factory()
    student = _add_student(session, "STUDENT400")
    counsellor = _add_counsellor(session, "9876", "Test Counsellor")
    session.add(
        StudentCounsellorAssignment(
            student_id=student.id,
            counsellor_id=counsellor.id,
        )
    )
    session.commit()
    student_id = student.id
    session.close()
    _mock_workbook(
        monkeypatch,
        [_row("STUDENT400", "Test Counsellor", "")],
    )

    preview = _preview([])
    assert len(preview["plan"]["removed_assignments"]) == 1
    session = test_session_factory()
    assert (
        session.query(StudentCounsellorAssignment)
        .filter(StudentCounsellorAssignment.student_id == student_id)
        .first()
        is not None
    )
    session.close()

    result = _apply(preview["confirmation_token"])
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
    student = _add_student(session, "STUDENT450")
    old_counsellor = _add_counsellor(session, "9450", "Old Counsellor")
    new_counsellor = _add_counsellor(session, "9451", "New Counsellor")
    session.add(
        StudentCounsellorAssignment(
            student_id=student.id,
            counsellor_id=old_counsellor.id,
        )
    )
    session.commit()
    student_id = student.id
    new_counsellor_id = new_counsellor.id
    session.close()
    _mock_workbook(
        monkeypatch,
        [_row("STUDENT450", "New Counsellor", "9451")],
    )

    preview = _preview([])
    assert len(preview["plan"]["updated_assignments"]) == 1
    result = _apply(preview["confirmation_token"])

    session = test_session_factory()
    assignment = (
        session.query(StudentCounsellorAssignment)
        .filter(StudentCounsellorAssignment.student_id == student_id)
        .first()
    )
    assert assignment.counsellor_id == new_counsellor_id
    session.close()
    assert result["updated_assignments"] == 1


def test_mapping_confirmation_is_bound_to_previewing_hod_and_workbook(
    test_session_factory, monkeypatch
):
    session = test_session_factory()
    _add_student(session, "STUDENT500")
    session.commit()
    session.close()
    _mock_workbook(
        monkeypatch,
        [_row("STUDENT500", "New Counsellor", "2469")],
    )
    preview = _preview([])

    with pytest.raises(HTTPException) as wrong_hod:
        _apply(preview["confirmation_token"], user=_hod("HOD200"))
    assert wrong_hod.value.status_code == 403

    with pytest.raises(HTTPException) as different_workbook:
        _apply(preview["confirmation_token"], workbook=b"other workbook")
    assert different_workbook.value.status_code == 409


def test_mapping_confirmation_rejects_expired_token(
    test_session_factory, monkeypatch
):
    session = test_session_factory()
    _add_student(session, "STUDENT501")
    session.commit()
    session.close()
    _mock_workbook(
        monkeypatch,
        [_row("STUDENT501", "New Counsellor", "2470")],
    )
    preview = _preview([])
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

    with pytest.raises(HTTPException) as failure:
        _apply(expired_token)
    assert failure.value.status_code == 400


def test_mapping_confirmation_token_cannot_be_reused(
    test_session_factory, monkeypatch
):
    session = test_session_factory()
    student = _add_student(session, "STUDENT520")
    counsellor = _add_counsellor(session, "9520", "Existing Counsellor")
    session.add(
        StudentCounsellorAssignment(
            student_id=student.id,
            counsellor_id=counsellor.id,
        )
    )
    session.commit()
    session.close()
    _mock_workbook(
        monkeypatch,
        [_row("STUDENT520", "Existing Counsellor", "9520")],
    )
    preview = _preview([])

    _apply(preview["confirmation_token"])
    with pytest.raises(HTTPException) as failure:
        _apply(preview["confirmation_token"])
    assert failure.value.status_code == 409


def test_simultaneous_mapping_imports_cannot_reuse_confirmation_token(
    tmp_path, monkeypatch
):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'mapping-concurrency.db'}",
        connect_args={"check_same_thread": False, "timeout": 30},
    )
    Base.metadata.create_all(bind=engine)
    factory = sessionmaker(bind=engine)
    monkeypatch.setattr(counsellor_mapping_import, "SessionLocal", factory)

    session = factory()
    _add_student(session, "STUDENT530")
    session.commit()
    session.close()
    _mock_workbook(
        monkeypatch,
        [_row("STUDENT530", "New Counsellor", "2530")],
    )
    preview = _preview([])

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
            return _apply(preview["confirmation_token"])
        except Exception as exc:
            return exc

    try:
        with ThreadPoolExecutor(max_workers=2) as executor:
            first = executor.submit(apply)
            assert apply_entered.wait(timeout=10)
            second = executor.submit(apply)
            assert second_token_validated.wait(timeout=10)
            release_first_apply.set()
            results = [first.result(timeout=30), second.result(timeout=30)]
        successes = [result for result in results if isinstance(result, dict)]
        failures = [result for result in results if not isinstance(result, dict)]
        assert len(successes) == 1
        assert len(failures) == 1
        assert isinstance(failures[0], HTTPException)
        assert failures[0].status_code == 409
    finally:
        release_first_apply.set()
        engine.dispose()


def test_mapping_confirmation_rejects_stale_database_plan(
    test_session_factory, monkeypatch
):
    session = test_session_factory()
    student = _add_student(session, "STUDENT510")
    counsellor = _add_counsellor(session, "9510", "Existing Counsellor")
    session.commit()
    student_id = student.id
    counsellor_id = counsellor.id
    session.close()
    _mock_workbook(
        monkeypatch,
        [_row("STUDENT510", "Existing Counsellor", "9510")],
    )
    preview = _preview([])
    session = test_session_factory()
    session.add(
        StudentCounsellorAssignment(
            student_id=student_id,
            counsellor_id=counsellor_id,
        )
    )
    session.commit()
    session.close()

    with pytest.raises(HTTPException) as failure:
        _apply(preview["confirmation_token"])
    assert failure.value.status_code == 409


def test_mapping_import_rolls_back_all_changes_on_failure(
    test_session_factory, monkeypatch
):
    session = test_session_factory()
    rows = []
    for student_id, employee_id in (
        ("STUDENT600", "2601"),
        ("STUDENT601", "2602"),
    ):
        _add_student(session, student_id)
        rows.append(_row(student_id, f"Counsellor {employee_id}", employee_id))
    session.commit()
    session.close()
    _mock_workbook(monkeypatch, rows)
    preview = _preview([])
    apply_plan = counsellor_mapping_import._apply_import_plan

    def apply_then_fail(db, plan):
        apply_plan(db, plan)
        raise RuntimeError("simulated failure after applying the plan")

    monkeypatch.setattr(
        counsellor_mapping_import,
        "_apply_import_plan",
        apply_then_fail,
    )
    with pytest.raises(HTTPException) as failure:
        _apply(preview["confirmation_token"])
    assert failure.value.status_code == 500

    session = test_session_factory()
    assert session.query(User).filter(User.user_id.in_(["2601", "2602"])).count() == 0
    assert session.query(StudentCounsellorAssignment).count() == 0
    assert session.query(ConsumedMappingImportToken).count() == 0
    session.close()

    monkeypatch.setattr(
        counsellor_mapping_import,
        "_apply_import_plan",
        apply_plan,
    )
    result = _apply(preview["confirmation_token"])
    assert result["created_assignments"] == 2
    session = test_session_factory()
    assert session.query(User).filter(User.user_id.in_(["2601", "2602"])).count() == 2
    assert session.query(StudentCounsellorAssignment).count() == 2
    assert session.query(ConsumedMappingImportToken).count() == 1
    session.close()
