"""Deterministic orchestrator for student-facing academic support agents."""
from app.agents.student_support_agent import answer_student_question


def select_agent(question: str) -> str:
    text = " ".join((question or "").lower().split())
    if any(term in text for term in ("attendance", "present", "absent", "classes", "percentage")):
        return "attendance"
    if any(term in text for term in ("credit", "credits")):
        return "academic_records"
    if any(term in text for term in ("mark", "grade", "result", "backlog", "detention")):
        return "academic_records"
    if any(term in text for term in ("profile", "semester", "specialization", "cgpa", "department", "year")):
        return "academic_profile"
    return "student_support"


def orchestrate_student_question(db, student, question: str) -> dict:
    """Route to the grounded support capability and return traceable routing metadata."""
    selected = select_agent(question)
    result = answer_student_question(db, student, question)
    result["orchestrator"] = {
        "selected_agent": selected,
        "execution_mode": "deterministic",
        "llm_used": False,
    }
    return result
