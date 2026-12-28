"""Grounded student-support assistant with deterministic, database-backed answers.

This first version intentionally does not call an LLM. It only reports persisted
attendance and academic facts and clearly identifies missing information.
"""
from app.agents.attendance_agent import build_attendance_summary
from app.services.academic_records_service import build_student_academic_record


def _contains_any(question: str, terms: tuple[str, ...]) -> bool:
    return any(term in question for term in terms)


def answer_student_question(db, student, question: str) -> dict:
    """Answer common student-support questions without inventing academic facts."""
    normalized = " ".join(question.lower().strip().split())
    if not normalized:
        return {
            "agent": "student_support",
            "topic": "general",
            "answer": "Please enter a question about attendance, credits, marks, results, or your academic profile.",
            "source": "guidance",
            "grounded": True,
        }

    if _contains_any(normalized, ("attendance", "present", "absent", "classes", "percentage")):
        summary = build_attendance_summary(db, student)
        overall = summary.get("overall_attendance")
        if overall is None:
            answer = "Your overall attendance cannot be calculated because valid class-count data is not available."
        else:
            answer = (
                f"Your overall attendance is {overall:.2f}% ({summary['classes_attended']} "
                f"of {summary['classes_conducted']} classes). Current status: "
                f"{summary['overall_status']}."
            )
        low = [
            item for item in summary["subjects"]
            if item["attendance_percentage"] is not None and item["attendance_percentage"] <= 85
        ]
        if low:
            details = ", ".join(
                f"{item['subject_name']}: {item['attendance_percentage']:.2f}%"
                for item in low
            )
            answer += f" Subjects at or below 85%: {details}."
        no_data = [item["subject_name"] for item in summary["subjects"] if item["attendance_percentage"] is None]
        if no_data:
            answer += " No valid class-count data: " + ", ".join(no_data) + "."
        return {"agent": "student_support", "topic": "attendance", "answer": answer,
                "source": "attendance_records", "grounded": True, "data": summary}

    if not _contains_any(normalized, ("credit", "credits", "mark", "grade", "result", "backlog", "detention", "profile", "semester", "specialization", "cgpa", "department", "year")):
        return {
            "agent": "student_support",
            "topic": "general",
            "answer": "I can help with attendance, verified credits, marks and result records, backlog history, or your academic profile. Please ask about one of these topics.",
            "source": "guidance",
            "grounded": True,
        }

    record = build_student_academic_record(db, student)
    if _contains_any(normalized, ("credit", "credits")):
        credits = record.get("credits") or {}
        if credits.get("status") != "VERIFIED":
            answer = "Your credit progress is not verified yet, so I cannot confirm completed or remaining credits."
        else:
            completed = credits.get("completed_credits")
            required = credits.get("required_credits")
            if completed is None or required is None:
                answer = "Your credit record is marked verified, but the completed or required credit value is missing."
            else:
                answer = f"Your verified credit progress is {completed} out of {required} required credits."
        return {"agent": "student_support", "topic": "credits", "answer": answer,
                "source": "verified_credit_progress", "grounded": True}

    if _contains_any(normalized, ("mark", "grade", "result", "backlog", "detention")):
        courses = record.get("registered_courses", [])
        results = record.get("official_result_evidence", [])
        verified_backlogs = [item for item in record.get("backlog_history", []) if item.get("verified")]
        answer = (
            f"I found {len(courses)} registered course records and {len(results)} official result-evidence "
            f"records. There are {len(verified_backlogs)} verified backlog-history records."
        )
        if not record.get("data_completeness", {}).get("marks_available"):
            answer += " Assessment marks are not available in the imported records."
        answer += " Official result evidence is shown separately and is not automatically treated as marks or backlog status."
        return {"agent": "student_support", "topic": "academic_records", "answer": answer,
                "source": "academic_records", "grounded": True}

    profile_fields = ("programme", "current_semester", "specialization", "current_academic_category", "cgpa")
    if _contains_any(normalized, ("profile", "semester", "specialization", "cgpa", "department", "year")):
        available = [f"{field.replace('_', ' ')}: {record[field]}" for field in profile_fields if record.get(field) is not None]
        available.extend([
            f"department: {record['department']}" if record.get("department") else "",
            f"study year: {record['study_year']}" if record.get("study_year") is not None else "",
        ])
        available = [item for item in available if item]
        answer = "Your available academic profile details are: " + "; ".join(available) + "." if available else "Your academic profile details are not available in the imported records."
        return {"agent": "student_support", "topic": "profile", "answer": answer,
                "source": "academic_profile", "grounded": True}

    return {
        "agent": "student_support",
        "topic": "general",
        "answer": "I can help with attendance, verified credits, marks and result records, backlog history, or your academic profile. Please ask about one of these topics.",
        "source": "guidance",
        "grounded": True,
    }
