"""Provision demo student, parent, and counsellor accounts.

Run from backend:
  python scripts/provision_accounts.py --dry-run
  python scripts/provision_accounts.py --apply --counsellors path/to/counsellors.xlsx

Students and parents are derived from the existing SQLite student roster.
Counsellors are created from a supplied Excel/CSV employee list. Required columns
are configurable. Temporary passwords are bcrypt-hashed and never printed.
"""
import argparse
import sys
from pathlib import Path

import pandas as pd
from passlib.context import CryptContext

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from app.database import SessionLocal  # noqa: E402
from app.models.user import User  # noqa: E402
from app.models.student import Student  # noqa: E402
from app.models.parent import Parent  # noqa: E402
from app.models.counsellor import Counsellor  # noqa: E402

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def clean(value):
    if pd.isna(value):
        return ""
    text = str(value).strip()
    return text[:-2] if text.endswith(".0") else text


def initial_password(user_id):
    return f"{user_id}_password"


def read_counsellors(path, employee_column, name_column):
    if not path:
        return []
    file_path = Path(path)
    if not file_path.exists():
        raise FileNotFoundError(f"Counsellor workbook not found: {file_path}")
    frame = (
        pd.read_excel(file_path)
        if file_path.suffix.lower() in {".xlsx", ".xls"}
        else pd.read_csv(file_path)
    )
    missing = {employee_column, name_column} - set(frame.columns)
    if missing:
        raise ValueError(
            f"Missing columns {sorted(missing)}. Available columns: {list(frame.columns)}"
        )
    records, seen = [], set()
    for _, row in frame.iterrows():
        employee_id, name = clean(row[employee_column]), clean(row[name_column])
        if not employee_id or not name:
            continue
        if employee_id in seen:
            raise ValueError(f"Duplicate counsellor employee ID: {employee_id}")
        seen.add(employee_id)
        records.append((employee_id, name))
    return records


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true", help="Write changes; default is dry-run.")
    parser.add_argument("--counsellors", help="Counsellor .xlsx/.xls/.csv employee list.")
    parser.add_argument("--employee-id-column", default="employee_id")
    parser.add_argument("--name-column", default="name")
    parser.add_argument("--department", default="Internet of Things")
    args = parser.parse_args()

    counsellors = read_counsellors(
        args.counsellors, args.employee_id_column, args.name_column
    )
    db = SessionLocal()
    counts = {
        "student_created": 0, "student_existing": 0,
        "parent_created": 0, "parent_existing": 0,
        "counsellor_created": 0, "counsellor_existing": 0,
    }
    try:
        students = db.query(Student).order_by(Student.student_id).all()
        if not students:
            raise RuntimeError("No students found in SQLite. Import the student roster first.")

        # Validate all requested identifiers before writing anything.
        planned = []
        for student in students:
            sid = clean(student.student_id)
            if not sid:
                raise ValueError(f"Student row {student.id} has an empty registration ID.")
            student_user = db.query(User).filter(User.user_id == sid).first()
            if student_user and student_user.role != "student":
                raise ValueError(f"User ID {sid} already exists with role {student_user.role!r}.")
            parent_id = f"PAR{sid}"
            parent_user = db.query(User).filter(User.user_id == parent_id).first()
            if parent_user and parent_user.role != "parent":
                raise ValueError(f"User ID {parent_id} already exists with role {parent_user.role!r}.")
            planned.append((student, sid))

        for employee_id, _ in counsellors:
            user = db.query(User).filter(User.user_id == employee_id).first()
            if user and user.role != "counsellor":
                raise ValueError(f"Employee ID {employee_id} already belongs to role {user.role!r}.")

        print("Account provisioning preview")
        print(f"Students found: {len(students)}")
        print(f"Counsellors in supplied file: {len(counsellors)}")
        print(f"Mode: {'APPLY' if args.apply else 'DRY RUN — no database changes'}")
        if not args.apply:
            print("Review this summary, back up college.db, then rerun with --apply.")
            return

        for student, sid in planned:
            existing_user = db.query(User).filter(User.user_id == sid).first()
            if not existing_user:
                previous_user = db.query(User).filter(User.id == student.user_id).first()
                display_name = previous_user.name if previous_user else f"Student {sid}"
                existing_user = User(
                    user_id=sid,
                    name=display_name,
                    email=None,
                    password_hash=pwd_context.hash(initial_password(sid)),
                    role="student",
                    must_change_password=True,
                )
                db.add(existing_user)
                db.flush()
                student.user_id = existing_user.id
                counts["student_created"] += 1
            else:
                counts["student_existing"] += 1
                # Keep existing credentials unchanged. Only fix the profile link.
                student.user_id = existing_user.id

            parent_id = f"PAR{sid}"
            parent_user = db.query(User).filter(User.user_id == parent_id).first()
            if not parent_user:
                parent_user = User(
                    user_id=parent_id,
                    name=f"Parent of {sid}",
                    email=None,
                    password_hash=pwd_context.hash(initial_password(parent_id)),
                    role="parent",
                    must_change_password=True,
                )
                db.add(parent_user)
                db.flush()
                counts["parent_created"] += 1
            else:
                counts["parent_existing"] += 1

            parent_record = db.query(Parent).filter(Parent.student_id == student.id).first()
            if not parent_record:
                db.add(Parent(
                    user_id=parent_user.id,
                    student_id=student.id,
                    phone=student.parent_phone,
                ))
            elif parent_record.user_id != parent_user.id:
                # This demo provisions one parent login per student.
                parent_record.user_id = parent_user.id

        for employee_id, name in counsellors:
            user = db.query(User).filter(User.user_id == employee_id).first()
            if not user:
                user = User(
                    user_id=employee_id,
                    name=name,
                    email=None,
                    password_hash=pwd_context.hash(initial_password(employee_id)),
                    role="counsellor",
                    must_change_password=True,
                )
                db.add(user)
                db.flush()
                db.add(Counsellor(
                    user_id=user.id, department=args.department, phone=None
                ))
                counts["counsellor_created"] += 1
            else:
                counts["counsellor_existing"] += 1
                user.name = name
                counsellor_record = db.query(Counsellor).filter(
                    Counsellor.user_id == user.id
                ).first()
                if not counsellor_record:
                    db.add(Counsellor(
                        user_id=user.id, department=args.department, phone=None
                    ))

        db.commit()
        print("Provisioning completed. Passwords were not printed.")
        for key, value in counts.items():
            print(f"{key}: {value}")
        print("New accounts must change their initial password at first login.")
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    main()
