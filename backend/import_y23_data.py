"""
Import Y23 IoT students, subjects, and attendance into the local College Management DB.

Run from the backend folder:
  python import_y23_data.py
  python import_y23_data.py --apply

Default is DRY RUN. Only --apply changes the database.
Requires:
  backend/import_data/Y23_student_subject_templates_without_2200100073.xlsx
  backend/import_data/Y23 IoT_8-10-26.zip

IMPORTANT:
- Backs up college.db before applying changes.
- Excludes student ID 2200100073.
- Creates missing student logins as STU_<student_id> with random initial passwords.
- Writes those initial passwords to import_data/student_initial_credentials.csv.
  Keep that file private and do not commit it to GitHub.
- This project currently compares passwords as plain text; this is development-only.
  Add proper password hashing and a reset flow before real use/deployment.
"""

import argparse
import csv
import secrets
import shutil
import sys
import zipfile
from collections import Counter
from datetime import datetime
from pathlib import Path

import pandas as pd
from sqlalchemy.exc import SQLAlchemyError

from app.database import SessionLocal, engine
from app.models.user import User
from app.models.student import Student
from app.models.subject import Subject
from app.models.department import Department
from app.models.attendance import Attendance

EXCLUDED_STUDENT_IDS = {"2200100073"}
DEPARTMENT_CODE = "IOT"
DEPARTMENT_NAME = "Internet of Things"
STUDENT_YEAR = 4
STUDENT_ROLE = "student"

BASE_DIR = Path(__file__).resolve().parent
IMPORT_DIR = BASE_DIR / "import_data"
WORKBOOK_PATH = IMPORT_DIR / "Y23_student_subject_templates_without_2200100073.xlsx"
ATTENDANCE_ZIP_PATH = IMPORT_DIR / "Y23 IoT_8-10-26.zip"
CREDENTIALS_PATH = IMPORT_DIR / "student_initial_credentials.csv"
DB_PATH = BASE_DIR / "college.db"


def clean_id(value):
    if pd.isna(value):
        return ""
    text = str(value).strip()
    if text.endswith(".0"):
        text = text[:-2]
    return text


def read_students_and_subjects():
    if not WORKBOOK_PATH.exists():
        raise FileNotFoundError(f"Workbook not found: {WORKBOOK_PATH}")
    workbook = pd.ExcelFile(WORKBOOK_PATH)
    students_df = pd.read_excel(workbook, sheet_name="Students")
    subjects_df = pd.read_excel(workbook, sheet_name="Subjects")

    required_student_cols = {"student_id", "full_name", "department", "year"}
    required_subject_cols = {"subject_code"}  # fallback handled below
    missing = required_student_cols - set(students_df.columns)
    if missing:
        raise ValueError(f"Students sheet is missing columns: {sorted(missing)}")

    # Support the provided template's actual column names.
    code_col = "subject_code" if "subject_code" in subjects_df.columns else (
        "coursecode" if "coursecode" in subjects_df.columns else (
            "code" if "code" in subjects_df.columns else None
        )
    )
    if code_col is None:
        # In the current template, the first column is the course code.
        code_col = subjects_df.columns[0]

    students = {}
    for _, row in students_df.iterrows():
        student_id = clean_id(row["student_id"])
        if not student_id or student_id in EXCLUDED_STUDENT_IDS:
            continue
        name = "" if pd.isna(row["full_name"]) else str(row["full_name"]).strip()
        if not name:
            raise ValueError(f"Student {student_id} has a blank name in the workbook.")
        students[student_id] = {
            "student_id": student_id,
            "name": name,
            "department": DEPARTMENT_NAME,
            "year": STUDENT_YEAR,
            "phone": None if "phone (optional)" not in students_df.columns or pd.isna(row.get("phone (optional)")) else str(row.get("phone (optional)")).strip(),
            "parent_phone": None if "parent_phone (optional)" not in students_df.columns or pd.isna(row.get("parent_phone (optional)")) else str(row.get("parent_phone (optional)")).strip(),
        }

    subjects = {}
    for _, row in subjects_df.iterrows():
        code = clean_id(row[code_col])
        if not code or code.lower() == "nan":
            continue
        # Use a neutral temporary display name because official subject names were not supplied.
        subjects[code] = f"Subject {code}"

    if len(students) != 78:
        raise ValueError(f"Expected 78 students after exclusion; found {len(students)}.")
    if len(subjects) != 39:
        raise ValueError(f"Expected 39 unique subject codes; found {len(subjects)}.")
    return students, subjects


def read_attendance(students, subjects):
    if not ATTENDANCE_ZIP_PATH.exists():
        raise FileNotFoundError(f"Attendance ZIP not found: {ATTENDANCE_ZIP_PATH}")

    required = {
        "student_uni_id", "coursecode", "attendance_percentage",
        "l_actual_conducted", "t_actual_conducted", "p_actual_conducted", "s_actual_conducted",
        "l_attended", "t_attended", "p_attended", "s_attended",
    }
    records = {}
    skipped_excluded = 0
    skipped_unknown = 0
    csv_count = 0

    with zipfile.ZipFile(ATTENDANCE_ZIP_PATH) as archive:
        names = [n for n in archive.namelist() if n.lower().endswith(".csv")]
        if not names:
            raise ValueError("No CSV files found inside the attendance ZIP.")
        for name in names:
            with archive.open(name) as stream:
                df = pd.read_csv(stream)
            csv_count += 1
            missing = required - set(df.columns)
            if missing:
                raise ValueError(f"{name} is missing columns: {sorted(missing)}")

            for _, row in df.iterrows():
                student_id = clean_id(row["student_uni_id"])
                course_code = clean_id(row["coursecode"])
                if student_id in EXCLUDED_STUDENT_IDS:
                    skipped_excluded += 1
                    continue
                if student_id not in students or course_code not in subjects:
                    skipped_unknown += 1
                    continue

                key = (student_id, course_code)
                if key in records:
                    raise ValueError(
                        f"Duplicate student-course attendance found: {student_id}, {course_code}. "
                        "Stop import and review duplicate CSV exports first."
                    )

                def num(col):
                    value = row[col]
                    return 0 if pd.isna(value) else float(value)

                conducted = sum(num(c) for c in (
                    "l_actual_conducted", "t_actual_conducted",
                    "p_actual_conducted", "s_actual_conducted"
                ))
                attended = sum(num(c) for c in ("l_attended", "t_attended", "p_attended", "s_attended"))
                percentage = num("attendance_percentage")
                if conducted < 0 or attended < 0 or attended > conducted:
                    raise ValueError(
                        f"Invalid class counts for student {student_id}, course {course_code}: "
                        f"attended={attended}, conducted={conducted}"
                    )
                if not 0 <= percentage <= 100:
                    raise ValueError(f"Invalid attendance percentage for {student_id}, {course_code}: {percentage}")

                records[key] = {
                    "student_id": student_id,
                    "course_code": course_code,
                    "conducted": int(round(conducted)),
                    "attended": int(round(attended)),
                    "percentage": percentage,
                }

    return records, csv_count, skipped_excluded, skipped_unknown


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true", help="Actually write records to the database.")
    args = parser.parse_args()

    students, subjects = read_students_and_subjects()
    attendance, csv_count, skipped_excluded, skipped_unknown = read_attendance(students, subjects)

    print("Y23 IoT import summary")
    print(f"Mode: {'APPLY CHANGES' if args.apply else 'DRY RUN — database will not be changed'}")
    print(f"Students in workbook: {len(students)}")
    print(f"Unique subject codes: {len(subjects)}")
    print(f"Attendance CSV files: {csv_count}")
    print(f"Attendance student-course rows ready: {len(attendance)}")
    print(f"Rows skipped for excluded ID 2200100073: {skipped_excluded}")
    print(f"Rows skipped for IDs/codes not in workbook: {skipped_unknown}")

    if not args.apply:
        print("\nReview the summary. To make the changes, run: python import_y23_data.py --apply")
        return

    if not DB_PATH.exists():
        raise FileNotFoundError(
            f"Database not found at {DB_PATH}. Start/run the app from the backend folder first."
        )

    backup_path = BASE_DIR / f"college_backup_before_y23_import_{datetime.now():%Y%m%d_%H%M%S}.db"
    shutil.copy2(DB_PATH, backup_path)
    print(f"\nDatabase backup created: {backup_path.name}")

    db = SessionLocal()
    new_credentials = []
    try:
        department = db.query(Department).filter(Department.code == DEPARTMENT_CODE).first()
        if not department:
            department = db.query(Department).filter(Department.name == DEPARTMENT_NAME).first()
        if not department:
            department = Department(name=DEPARTMENT_NAME, code=DEPARTMENT_CODE)
            db.add(department)
            db.flush()

        user_created = 0
        student_created = 0
        subject_created = 0
        attendance_created = 0
        attendance_updated = 0

        # Create/update subjects using codes as stable identifiers.
        subject_objects = {}
        for code, temp_name in subjects.items():
            subject = db.query(Subject).filter(Subject.code == code).first()
            if subject:
                # Do not overwrite an existing official subject name.
                subject_objects[code] = subject
                continue
            subject = Subject(
                name=temp_name,
                code=code,
                department_id=department.id,
                year=STUDENT_YEAR,
            )
            db.add(subject)
            db.flush()
            subject_objects[code] = subject
            subject_created += 1

        student_objects = {}
        for student_id, info in students.items():
            login_id = f"STU_{student_id}"
            user = db.query(User).filter(User.user_id == login_id).first()
            if not user:
                initial_password = secrets.token_urlsafe(12)
                user = User(
                    user_id=login_id,
                    name=info["name"],
                    email=None,
                    password_hash=initial_password,  # matches the current development-only login implementation
                    role=STUDENT_ROLE,
                )
                db.add(user)
                db.flush()
                user_created += 1
                new_credentials.append((login_id, initial_password))

            user.name = info["name"]
            user.role = STUDENT_ROLE

            student = db.query(Student).filter(Student.student_id == student_id).first()
            if student:
                student.user_id = user.id
                student.department = info["department"]
                student.year = info["year"]
                if info["phone"]:
                    student.phone = info["phone"]
                if info["parent_phone"]:
                    student.parent_phone = info["parent_phone"]
            else:
                student = Student(
                    user_id=user.id,
                    student_id=student_id,
                    department=info["department"],
                    year=info["year"],
                    phone=info["phone"],
                    parent_phone=info["parent_phone"],
                )
                db.add(student)
                db.flush()
                student_created += 1
            student_objects[student_id] = student

        db.flush()
        for key, record in attendance.items():
            student = student_objects[record["student_id"]]
            subject = subject_objects[record["course_code"]]
            existing = db.query(Attendance).filter(
                Attendance.student_id == student.id,
                Attendance.subject_id == subject.id,
            ).first()
            if existing:
                existing.classes_conducted = record["conducted"]
                existing.classes_attended = record["attended"]
                existing.percentage = record["percentage"]
                attendance_updated += 1
            else:
                db.add(Attendance(
                    student_id=student.id,
                    subject_id=subject.id,
                    classes_conducted=record["conducted"],
                    classes_attended=record["attended"],
                    percentage=record["percentage"],
                ))
                attendance_created += 1

        db.commit()

        if new_credentials:
            IMPORT_DIR.mkdir(parents=True, exist_ok=True)
            with CREDENTIALS_PATH.open("w", newline="", encoding="utf-8") as file:
                writer = csv.writer(file)
                writer.writerow(["user_id", "initial_password"])
                writer.writerows(new_credentials)

        print("\nImport completed successfully.")
        print(f"New User accounts: {user_created}")
        print(f"New Student records: {student_created}")
        print(f"New Subject records: {subject_created}")
        print(f"Attendance records created: {attendance_created}")
        print(f"Attendance records updated: {attendance_updated}")
        print(f"Initial credentials for newly created accounts: {CREDENTIALS_PATH.name if new_credentials else 'No new accounts needed'}")
        print("Existing users, subjects, and attendance records were reused/updated, not duplicated.")
        print("Verify the imported data before using it in the dashboards.")
    except Exception:
        db.rollback()
        print("\nImport failed; database transaction was rolled back.", file=sys.stderr)
        raise
    finally:
        db.close()


if __name__ == "__main__":
    main()
