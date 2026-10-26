"""Deterministic attendance rules with optional local Ollama wording."""
import os
import requests
from sqlalchemy.orm import Session
from app.models.attendance import Attendance
from app.models.student import Student
from app.models.subject import Subject
from app.models.user import User

def status(p):
    if p >= 85: return "GOOD"
    if p >= 75: return "NEEDS ATTENTION"
    return "ALERT"

def build_attendance_summary(db: Session, student: Student):
    user = db.query(User).filter(User.id == student.user_id).first()
    records = db.query(Attendance).filter(Attendance.student_id == student.id).all()
    subjects, conducted_total, attended_total = [], 0, 0
    for record in records:
        conducted = max(0, int(record.classes_conducted or 0))
        attended = max(0, int(record.classes_attended or 0))
        conducted_total += conducted
        attended_total += attended
        subject = db.query(Subject).filter(Subject.id == record.subject_id).first()
        percentage = float(record.percentage or 0)
        subjects.append({
            "subject_code": subject.code if subject else "Unknown",
            "subject_name": subject.name if subject else "Unknown subject",
            "attendance_percentage": round(percentage, 2),
            "status": status(percentage),
            "classes_conducted": conducted,
            "classes_attended": attended,
        })
    overall = round(attended_total * 100 / conducted_total, 2) if conducted_total else 0.0
    return {
        "student_id": student.student_id, "student_name": user.name if user else None,
        "year": student.year, "overall_attendance": overall, "overall_status": status(overall),
        "classes_conducted": conducted_total, "classes_attended": attended_total,
        "subjects": sorted(subjects, key=lambda x: x["attendance_percentage"]),
    }

def draft_parent_message(summary):
    low = [s for s in summary["subjects"] if s["attendance_percentage"] < 85]
    names = ", ".join(f'{s["subject_name"]} ({s["attendance_percentage"]}%)' for s in low) or "no subjects below 85%"
    fallback = (f'Attendance update for {summary.get("student_name") or summary["student_id"]}: '
                f'overall attendance is {summary["overall_attendance"]}%. Please review: {names}.')
    try:
        response = requests.post(os.getenv("OLLAMA_URL", "http://localhost:11434/api/generate"),
            json={"model": os.getenv("OLLAMA_MODEL", "qwen3:4b"), "stream": False,
                  "prompt": "Rewrite this as a polite simple English parent message. Do not add facts or change numbers. Return only the message: " + fallback},
            timeout=20)
        response.raise_for_status()
        text = response.json().get("response", "").strip()
        if text and len(text) <= 2000:
            return {"draft": text, "source": "ollama", "note": "Draft only; staff approval is required."}
    except (requests.RequestException, ValueError, TypeError):
        pass
    return {"draft": fallback, "source": "rule_based_fallback", "note": "Local LLM unavailable; staff approval is required."}
