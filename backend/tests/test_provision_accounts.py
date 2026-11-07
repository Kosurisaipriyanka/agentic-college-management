import sys

import pandas as pd
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.models.student import Student
from app.models.user import User
from scripts import provision_accounts


@pytest.fixture
def test_session_factory(monkeypatch):
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    factory = sessionmaker(bind=engine)
    monkeypatch.setattr(provision_accounts, "SessionLocal", factory)
    yield factory
    engine.dispose()


def _write_staff_workbook(path, rows):
    with pd.ExcelWriter(path) as workbook:
        pd.DataFrame([{"note": "The staff list follows"}]).to_excel(
            workbook,
            sheet_name="Instructions",
            index=False,
        )
        pd.DataFrame(rows).to_excel(
            workbook,
            sheet_name="HOD and Counsellors",
            index=False,
        )


def test_read_counsellors_selects_staff_sheet_and_filters_roles_case_insensitively(
    tmp_path,
):
    workbook_path = tmp_path / "staff.xlsx"
    _write_staff_workbook(
        workbook_path,
        [
            {
                "staff_id": "1001",
                "name": "Test HOD",
                "department": "IoT",
                "designation": "Head",
                "phone_number": "0000000000",
                "email": "hod@example.invalid",
                "role": " HOD ",
                "login_username": "1001",
            },
            {
                "staff_id": "2001",
                "name": "Counsellor One",
                "department": "IoT",
                "designation": "Staff",
                "phone_number": "",
                "email": "",
                "role": "Counsellor",
                "login_username": "2001",
            },
            {
                "staff_id": "2002",
                "name": "Counsellor Two",
                "department": "IoT",
                "designation": "Staff",
                "phone_number": "",
                "email": "",
                "role": "COUNSELLOR",
                "login_username": "2002",
            },
            {
                "staff_id": "2003",
                "name": "Counsellor Three",
                "department": "IoT",
                "designation": "Staff",
                "phone_number": "",
                "email": "",
                "role": "counsellor",
                "login_username": "2003",
            },
            {
                "staff_id": "2004",
                "name": "Counsellor Four",
                "department": "IoT",
                "designation": "Staff",
                "phone_number": "",
                "email": "",
                "role": "counsellor",
                "login_username": "2004",
            },
        ],
    )

    assert provision_accounts.read_counsellors(workbook_path) == [
        ("2001", "Counsellor One"),
        ("2002", "Counsellor Two"),
        ("2003", "Counsellor Three"),
        ("2004", "Counsellor Four"),
    ]


def test_read_counsellors_rejects_duplicate_counsellor_ids(tmp_path):
    workbook_path = tmp_path / "duplicate.xlsx"
    _write_staff_workbook(
        workbook_path,
        [
            {"staff_id": "2001", "name": "First", "role": "counsellor"},
            {"staff_id": "2001", "name": "Second", "role": "COUNSELLOR"},
            {"staff_id": "1001", "name": "Test HOD", "role": "hod"},
        ],
    )

    with pytest.raises(ValueError, match="Duplicate counsellor employee ID: 2001"):
        provision_accounts.read_counsellors(workbook_path)


@pytest.mark.parametrize(
    "row",
    [
        {"staff_id": "", "name": "Counsellor", "role": "counsellor"},
        {"staff_id": "2001", "name": "", "role": "counsellor"},
        {"staff_id": "", "name": "", "role": "counsellor"},
    ],
)
def test_read_counsellors_rejects_missing_ids_or_names(tmp_path, row):
    workbook_path = tmp_path / "missing.xlsx"
    _write_staff_workbook(workbook_path, [row])

    with pytest.raises(ValueError, match="missing employee ID or name"):
        provision_accounts.read_counsellors(workbook_path)


def test_apply_refuses_existing_hod_counsellor_id_without_modifying_accounts(
    tmp_path, monkeypatch, test_session_factory
):
    session = test_session_factory()
    student_user = User(
        user_id="STUDENT1",
        name="Existing Student",
        password_hash="existing-student-hash",
        role="student",
    )
    hod_user = User(
        user_id="1001",
        name="Existing HOD",
        password_hash="existing-hod-hash",
        role="hod",
    )
    session.add_all([student_user, hod_user])
    session.flush()
    session.add(
        Student(
            user_id=student_user.id,
            student_id="STUDENT1",
            department="Internet of Things",
            year=1,
        )
    )
    session.commit()
    session.close()

    counsellor_csv = tmp_path / "counsellors.csv"
    pd.DataFrame(
        [
            {
                "staff_id": "1001",
                "name": "Replacement Counsellor",
                "role": "counsellor",
            }
        ]
    ).to_csv(counsellor_csv, index=False)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "provision_accounts.py",
            "--apply",
            "--counsellors",
            str(counsellor_csv),
        ],
    )

    with pytest.raises(ValueError, match="already belongs to role 'hod'"):
        provision_accounts.main()

    session = test_session_factory()
    existing_hod = session.query(User).filter(User.user_id == "1001").one()
    assert existing_hod.role == "hod"
    assert existing_hod.name == "Existing HOD"
    assert existing_hod.password_hash == "existing-hod-hash"
    assert session.query(User).filter(User.user_id == "PARSTUDENT1").count() == 0
    assert session.query(User).filter(User.user_id == "1001").count() == 1
    session.close()


def test_csv_without_role_column_preserves_legacy_counsellor_input(tmp_path):
    csv_path = tmp_path / "legacy-counsellors.csv"
    pd.DataFrame(
        [
            {"staff_id": "2001", "name": "First"},
            {"staff_id": "2002", "name": "Second"},
        ]
    ).to_csv(csv_path, index=False)

    assert provision_accounts.read_counsellors(csv_path) == [
        ("2001", "First"),
        ("2002", "Second"),
    ]
