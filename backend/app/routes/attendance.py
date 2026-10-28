
from fastapi import APIRouter, UploadFile, File, HTTPException
from sqlalchemy.exc import SQLAlchemyError
import pandas as pd
import os
import math
import uuid

from app.database import SessionLocal
from app.models.student import Student
from app.models.user import User
from app.models.subject import Subject
from app.models.attendance import Attendance
from app.models.attendance_sync import AttendanceSync
from fastapi import Depends
from app.utils.auth_utils import require_role

router = APIRouter(
    prefix="/attendance",
    tags=["Attendance"]
)

UPLOAD_DIR = "uploads"
MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MiB
os.makedirs(UPLOAD_DIR, exist_ok=True)

REQUIRED_COLUMNS = [
    "student_uni_id",
    "coursecode",
    "attendance_percentage"
]

CONDUCTED_COLUMNS = [
    "l_actual_conducted",
    "t_actual_conducted",
    "p_actual_conducted",
    "s_actual_conducted"
]

ATTENDED_COLUMNS = [
    "l_attended",
    "t_attended",
    "p_attended",
    "s_attended"
]


def validate_class_count_columns(available_columns):
    """Require matching class-count columns so weighted attendance stays valid."""
    available = set(available_columns)
    pairs = list(zip(CONDUCTED_COLUMNS, ATTENDED_COLUMNS))
    present_pairs = [
        (conducted, attended)
        for conducted, attended in pairs
        if conducted in available or attended in available
    ]
    if not present_pairs:
        raise ValueError(
            "Class-count columns are required to calculate overall attendance accurately"
        )
    missing = []
    for conducted, attended in present_pairs:
        if conducted not in available:
            missing.append(conducted)
        if attended not in available:
            missing.append(attended)
    if missing:
        raise ValueError(
            "Matching class-count columns are missing: " + ", ".join(missing)
        )


def get_number(value, field_name):
    """Convert a value to a finite number or reject it."""
    if pd.isna(value) or str(value).strip() == "":
        raise ValueError(f"{field_name} is missing")

    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{field_name} must be numeric")

    if not math.isfinite(number):
        raise ValueError(f"{field_name} must be a finite number")

    return number


def get_class_count(row, columns, available_columns):
    """Add the class counts from the available ERP columns."""
    total = 0

    for column in columns:
        if column in available_columns:
            value = row[column]

            if pd.isna(value) or str(value).strip() == "":
                continue

            number = get_number(value, column)

            if number < 0:
                raise ValueError(
                    f"{column} cannot be negative"
                )

            if not number.is_integer():
                raise ValueError(
                    f"{column} must be a whole number"
                )

            total += int(number)

    return total


def validate_attendance_percentage(
    percentage,
    classes_attended,
    classes_conducted,
):
    """Require the imported percentage to match the counts, rounded to 2 decimals."""
    expected = (
        round(classes_attended / classes_conducted * 100, 2)
        if classes_conducted
        else 0.0
    )
    if percentage != expected:
        raise ValueError(
            "Attendance percentage must match attended/conducted counts "
            f"(expected {expected:.2f})"
        )


@router.post("/upload")
async def upload_attendance(
    file: UploadFile = File(...),
    current_user=Depends(require_role("hod"))
):
    original_filename = os.path.basename(file.filename or "")

    if not original_filename:
        raise HTTPException(
            status_code=400,
            detail="A filename is required"
        )

    extension = os.path.splitext(original_filename)[1].lower()

    if extension not in [".csv", ".xlsx"]:
        raise HTTPException(
            status_code=400,
            detail="Only CSV and XLSX files are supported"
        )

    # Use a unique physical filename to avoid overwriting uploads.
    stored_filename = f"{uuid.uuid4().hex}{extension}"
    file_path = os.path.join(UPLOAD_DIR, stored_filename)

    db = SessionLocal()
    sync_id = None

    try:
        # Save the uploaded file.
        content = await file.read(MAX_UPLOAD_BYTES + 1)

        if not content:
            raise HTTPException(
                status_code=400,
                detail="The uploaded file is empty"
            )
        if len(content) > MAX_UPLOAD_BYTES:
            raise HTTPException(
                status_code=413,
                detail="File is too large; maximum upload size is 10 MiB"
            )

        with open(file_path, "wb") as buffer:
            buffer.write(content)

        # Read the file.
        try:
            if extension == ".csv":
                df = pd.read_csv(file_path)
            else:
                df = pd.read_excel(file_path)
        except Exception as read_error:
            raise HTTPException(
                status_code=400,
                detail=f"Could not read the uploaded file: {str(read_error)}"
            )

        # Remove accidental spaces from column names.
        df.columns = [
            str(column).strip()
            for column in df.columns
        ]

        missing_columns = [
            column for column in REQUIRED_COLUMNS
            if column not in df.columns
        ]

        if missing_columns:
            raise HTTPException(
                status_code=400,
                detail={
                    "message": "Required columns are missing",
                    "missing_columns": missing_columns
                }
            )

        try:
            validate_class_count_columns(df.columns)
        except ValueError as column_error:
            raise HTTPException(status_code=400, detail=str(column_error))

        # Create an import history record.
        sync = AttendanceSync(
            filename=original_filename,
            uploaded_by=db.query(User.id).filter(
                User.user_id == current_user["user_id"]
            ).scalar(),
            total_records=len(df),
            created_records=0,
            updated_records=0,
            skipped_records=0,
            status="PENDING",
            message="Attendance import started"
        )

        db.add(sync)
        db.commit()
        db.refresh(sync)
        sync_id = sync.id

        created = 0
        updated = 0
        skipped = 0
        errors = []

        # Detect duplicate student-subject combinations.
        processed_pairs = set()

        for index, row in df.iterrows():
            row_number = index + 2  # Header is row 1 in the file.

            try:
                student_value = row["student_uni_id"]
                course_value = row["coursecode"]

                if pd.isna(student_value) or str(student_value).strip() == "":
                    raise ValueError("Student ID is missing")

                if pd.isna(course_value) or str(course_value).strip() == "":
                    raise ValueError("Course code is missing")

                student_uni_id = str(student_value).strip()
                coursecode = str(course_value).strip()

                # Handle IDs imported from Excel as numbers.
                if student_uni_id.endswith(".0"):
                    student_uni_id = student_uni_id[:-2]

                if coursecode.endswith(".0"):
                    coursecode = coursecode[:-2]

                pair = (student_uni_id, coursecode)

                if pair in processed_pairs:
                    raise ValueError(
                        "Duplicate student ID and course code in this upload"
                    )

                processed_pairs.add(pair)

                # Validate attendance percentage.
                percentage = get_number(
                    row["attendance_percentage"],
                    "attendance_percentage"
                )

                if not 0 <= percentage <= 100:
                    raise ValueError(
                        "Attendance percentage must be between 0 and 100"
                    )

                # Validate class counts.
                classes_conducted = get_class_count(
                    row,
                    CONDUCTED_COLUMNS,
                    df.columns
                )

                classes_attended = get_class_count(
                    row,
                    ATTENDED_COLUMNS,
                    df.columns
                )

                if classes_attended > classes_conducted:
                    raise ValueError(
                        "Attended classes cannot exceed conducted classes"
                    )

                validate_attendance_percentage(
                    percentage,
                    classes_attended,
                    classes_conducted,
                )

                # Find the student.
                student = db.query(Student).filter(
                    Student.student_id == student_uni_id
                ).first()

                if not student:
                    skipped += 1
                    errors.append(
                        f"Row {row_number}: Student not found: "
                        f"{student_uni_id}"
                    )
                    continue

                # Find the subject.
                subject = db.query(Subject).filter(
                    Subject.code == coursecode
                ).first()

                if not subject:
                    skipped += 1
                    errors.append(
                        f"Row {row_number}: Subject not found: "
                        f"{coursecode}"
                    )
                    continue

                # Update an existing attendance record or create one.
                attendance = db.query(Attendance).filter(
                    Attendance.student_id == student.id,
                    Attendance.subject_id == subject.id
                ).first()

                if attendance:
                    attendance.classes_conducted = classes_conducted
                    attendance.classes_attended = classes_attended
                    attendance.percentage = percentage
                    updated += 1
                else:
                    attendance = Attendance(
                        student_id=student.id,
                        subject_id=subject.id,
                        classes_conducted=classes_conducted,
                        classes_attended=classes_attended,
                        percentage=percentage
                    )

                    db.add(attendance)
                    created += 1

            except ValueError as row_error:
                skipped += 1
                errors.append(
                    f"Row {row_number}: {str(row_error)}"
                )

        # Save all valid attendance changes.
        sync.created_records = created
        sync.updated_records = updated
        sync.skipped_records = skipped

        if skipped == 0:
            sync.status = "SUCCESS"
            sync.message = "Attendance imported successfully"
        else:
            sync.status = "PARTIAL"
            sync.message = (
                f"Import completed with {skipped} skipped rows"
            )

        db.commit()

        return {
            "message": "Attendance import completed",
            "filename": original_filename,
            "total_rows": len(df),
            "created": created,
            "updated": updated,
            "skipped": skipped,
            "status": sync.status,
            "sync_history_id": sync.id,
            "errors": errors
        }

    except HTTPException:
        raise

    except Exception as error:
        db.rollback()

        # Record an unexpected failure in the import history.
        if sync_id is not None:
            try:
                history = db.query(AttendanceSync).filter(
                    AttendanceSync.id == sync_id
                ).first()

                if history:
                    history.status = "FAILED"
                    history.message = str(error)[:250]
                    db.commit()
            except Exception:
                db.rollback()

        if isinstance(error, SQLAlchemyError):
            raise HTTPException(
                status_code=500,
                detail="A database error occurred during attendance import"
            )

        raise HTTPException(
            status_code=500,
            detail="Attendance import failed"
        )

    finally:
        db.close()
        await file.close()
