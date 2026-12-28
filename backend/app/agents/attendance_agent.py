"""Deterministic attendance rules with lightweight, conditional Ollama wording."""
import os

import requests
from sqlalchemy.orm import Session

from app.models.attendance import Attendance
from app.models.student import Student
from app.models.subject import Subject
from app.models.user import User


def status(p):
    if p is None:
        return "NO DATA"
    if p < 75:
        return "ALERT"
    if p <= 85:
        return "MODERATE"
    return "GOOD"


def build_attendance_summary(db: Session, student: Student):
    """Build verified attendance facts from class counts; the LLM never calculates them."""
    user = db.query(User).filter(User.id == student.user_id).first()
    records = db.query(Attendance).filter(Attendance.student_id == student.id).all()
    subjects, conducted_total, attended_total = [], 0, 0
    for record in records:
        conducted = int(record.classes_conducted or 0)
        attended = int(record.classes_attended or 0)
        valid = conducted > 0 and 0 <= attended <= conducted
        percentage = attended * 100.0 / conducted if valid else None
        if valid:
            conducted_total += conducted
            attended_total += attended
        subject = db.query(Subject).filter(Subject.id == record.subject_id).first()
        subjects.append({
            "subject_code": subject.code if subject else "Unknown",
            "subject_name": subject.name if subject else "Unknown subject",
            "attendance_percentage": round(percentage, 2) if percentage is not None else None,
            "status": status(percentage),
            "classes_conducted": conducted,
            "classes_attended": attended,
        })
    overall = round(attended_total * 100 / conducted_total, 2) if conducted_total else None
    return {
        "student_id": student.student_id, "student_name": user.name if user else None,
        "year": student.year, "overall_attendance": overall, "overall_status": status(overall),
        "classes_conducted": conducted_total, "classes_attended": attended_total,
        "subjects": sorted(subjects, key=lambda x: (
            x["attendance_percentage"] is not None,
            x["attendance_percentage"] if x["attendance_percentage"] is not None else float("inf"),
        )),
    }


def draft_parent_message(summary):
    low = [s for s in summary["subjects"] if s["attendance_percentage"] is not None and s["attendance_percentage"] <= 85]
    names = ", ".join(
        f'{s["subject_name"]} ({s["attendance_percentage"]}%)' for s in low
    ) or "no subjects at or below 85%"
    fallback = (
        f'Attendance update for {summary.get("student_name") or summary["student_id"]}: '
        f'overall attendance is {summary["overall_attendance"] if summary["overall_attendance"] is not None else "unavailable"}%. Please review: {names}.'
    )

    # A template is enough for healthy attendance; avoid starting an LLM unnecessarily.
    needs_attention = (summary.get("overall_attendance") is not None and summary["overall_attendance"] <= 85) or bool(low)
    if not needs_attention:
        return {
            "draft": fallback,
            "source": "rule_based",
            "note": "No attendance alert; LLM not needed. Staff approval is required.",
        }

    try:
        response = requests.post(
            os.getenv("OLLAMA_URL", "http://localhost:11434/api/generate"),
            json={
                "model": os.getenv("OLLAMA_MODEL", "qwen2.5:1.5b"),
                "stream": False,
                "keep_alive": "5m",
                "prompt": (
                    "Rewrite this as one polite, simple-English message to a parent. "
                    "Do not add facts, advice, or change names or numbers. "
                    "Return only the message:\n" + fallback
                ),
                "options": {"temperature": 0.1, "num_predict": 128},
            },
            timeout=12,
        )
        response.raise_for_status()
        message = response.json().get("response", "").strip()
        if message and len(message) <= 2000:
            return {
                "draft": message,
                "source": "ollama",
                "note": "LLM wording only; attendance values come from the database. Staff approval is required.",
            }
    except (requests.RequestException, ValueError, TypeError):
        pass

    return {
        "draft": fallback,
        "source": "rule_based_fallback",
        "note": "Local LLM unavailable; staff approval is required.",
    }
