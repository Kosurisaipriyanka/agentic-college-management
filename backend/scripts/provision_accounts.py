"""Provision demo student, parent, and counsellor accounts.

Safe workflow from backend/:
  python scripts/provision_accounts.py
  python scripts/provision_accounts.py --counsellors "C:\\path\\to\\hod_counsellor_details_prefilled.xlsx"
  python scripts/provision_accounts.py --apply --counsellors "C:\\path\\to\\hod_counsellor_details_prefilled.xlsx"

Without --apply, this is a dry run. The apply operation requires a counsellor
file unless --students-parents-only is explicitly supplied.
Temporary passwords are bcrypt-hashed and never printed.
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

EMPLOYEE_ID_HEADERS = (
    "employee_id", "employee id", "emp_id", "emp id", "employee code",
    "emp code", "staff id", "staff_id", "faculty id", "faculty_id",
    "employee number", "employee no", "emp no", "id",
)
NAME_HEADERS = (
    "name", "employee name", "emp name", "staff name", "faculty name",
    "counsellor name", "full name", "name of employee",
)


def clean(value):
    if pd.isna(value):
        return ""
    text = str(value).strip()
    return text[:-2] if text.endswith(".0") else text


def normalized_header(value):
    return " ".join(str(value).strip().lower().replace("_", " ").replace("-", " ").split())


def initial_password(user_id):
    return f"{user_id}_password"


def choose_column(columns, requested, candidates, label):
    if requested:
        if requested not in columns:
            raise ValueError(
                f"Column {requested!r} not found. Available columns: {list(columns)}"
            )
        return requested
    lookup = {normalized_header(column): column for column in columns}
    for candidate in candidates:
        if candidate in lookup:
            return lookup[candidate]
    raise ValueError(
        f"Could not identify the {label} column automatically. "
        f"Available columns: {list(columns)}. "
        f"Pass the appropriate --employee-id-column or --name-column value."
    )


def read_counsellors(path, employee_column=None, name_column=None):
    if not path:
        return []
    file_path = Path(path)
    if not file_path.exists():
        raise FileNotFoundError(f"Counsellor workbook not found: {file_path}")
    if file_path.suffix.lower() in {".xlsx", ".xls"}:
        sheets = pd.read_excel(file_path, sheet_name=None, dtype=str)
        mapping_sheet = next(
            (
                sheet_name
                for sheet_name in sheets
                if sheet_name.strip().casefold() == "hod and counsellors"
            ),
            None,
        )
        frame = sheets[mapping_sheet] if mapping_sheet else next(iter(sheets.values()))
    else:
        frame = pd.read_csv(file_path, dtype=str)
    if frame.empty:
        raise ValueError(f"Counsellor file contains no rows: {file_path}")

    role_column = next(
        (
            column
            for column in frame.columns
            if normalized_header(column) == "role"
        ),
        None,
    )
    if role_column is not None:
        frame = frame[
            frame[role_column].map(clean).str.casefold() == "counsellor"
        ]
        if frame.empty:
            raise ValueError("No valid counsellor rows found in the supplied file.")

    employee_column = choose_column(
        frame.columns, employee_column, EMPLOYEE_ID_HEADERS, "employee ID"
    )
    name_column = choose_column(frame.columns, name_column, NAME_HEADERS, "name")

    records, seen = [], set()
    for row_number, (_, row) in enumerate(frame.iterrows(), start=2):
        employee_id, name = clean(row[employee_column]), clean(row[name_column])
        if not employee_id and not name:
            if role_column is None:
                continue
            raise ValueError(
                f"Counsellor row {row_number} has a missing employee ID or name."
            )
        if not employee_id or not name:
            raise ValueError(
                f"Counsellor row {row_number} has a missing employee ID or name."
            )
        if employee_id in seen:
            raise ValueError(f"Duplicate counsellor employee ID: {employee_id}")
        seen.add(employee_id)
        records.append((employee_id, name))

    if not records:
        raise ValueError("No valid counsellor rows found in the supplied file.")
    return records


def main():
    parser = argparse.ArgumentParser(
        description="Create student, parent, and counsellor demo accounts."
    )
    parser.add_argument(
        "--apply", action="store_true",
        help="Write changes. Without this flag, run a read-only dry run."
    )
    parser.add_argument(
        "--counsellors", help="Counsellor .xlsx/.xls/.csv employee list."
    )
    parser.add_argument(
        "--employee-id-column", default=None,
        help="Exact employee ID column heading (auto-detected by default)."
    )
    parser.add_argument(
        "--name-column", default=None,
        help="Exact counsellor name column heading (auto-detected by default)."
    )
    parser.add_argument(
        "--students-parents-only", action="store_true",
        help="Explicitly allow applying student/parent accounts without counsellor data."
    )
    parser.add_argument("--department", default="Internet of Things")
    args = parser.parse_args()

    if args.apply and not args.counsellors and not args.students_parents_only:
        parser.error(
            "--apply requires --counsellors so all requested roles can be provisioned. "
            "Use --students-parents-only only if you intentionally want to skip counsellors."
        )

    counsellors = read_counsellors(
        args.counsellors, args.employee_id_column, args.name_column
    )
    if args.apply and not counsellors and not args.students_parents_only:
        parser.error("No counsellors were loaded; refusing to perform a partial apply.")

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

        planned = []
        seen_student_ids = set()
        for student in students:
            sid = clean(student.student_id)
            if not sid:
                raise ValueError(f"Student row {student.id} has an empty registration ID.")
            if sid in seen_student_ids:
                raise ValueError(f"Duplicate student registration ID in database: {sid}")
            seen_student_ids.add(sid)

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
                raise ValueError(
                    f"Employee ID {employee_id} already belongs to role {user.role!r}."
                )

        print("Account provisioning preview (passwords are never printed)")
        print(f"Students found: {len(students)}")
        print(f"Counsellors found: {len(counsellors)}")
        print(f"Student/parent accounts planned: {len(planned) * 2}")
        print(f"Mode: {'APPLY' if args.apply else 'DRY RUN — no database changes'}")
        if not args.apply:
            print("No changes made. Back up college.db before applying.")
            if not counsellors:
                print("Counsellor accounts are not included: supply the counsellor workbook.")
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
                counts["student_created"] += 1
            else:
                counts["student_existing"] += 1
            # Always link the student profile to the registration-number account.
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
                # The requested demo convention is one parent login per student.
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
