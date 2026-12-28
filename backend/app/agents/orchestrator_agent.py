"""Deterministic orchestrator for grounded student-facing academic agents."""
from app.agents.course_tutor_agent import build_course_learning_guidance
from app.agents.student_support_agent import answer_student_question


def select_agent(question: str) -> str:
    text = " ".join((question or "").lower().split())
    learning_intent = (
        "teach me", "help me study", "help me learn", "explain this course",
        "explain the subject", "study plan", "revise", "revision",
        "syllabus", "course topic", "subject topic",
    )
    if any(term in text for term in learning_intent):
        return "course_tutor"
    if any(term in text for term in ("attendance", "present", "absent", "classes", "percentage")):
        return "attendance"
    if any(term in text for term in ("credit", "credits", "mark", "grade", "result", "backlog", "detention")):
        return "academic_records"
    if any(term in text for term in ("profile", "semester", "specialization", "cgpa", "department", "year")):
        return "academic_profile"
    return "student_support"


def orchestrate_student_question(db, student, question: str) -> dict:
    """Execute the selected grounded agent and expose accurate routing metadata."""
    selected = select_agent(question)
    if selected == "course_tutor":
        result = build_course_learning_guidance(db, student, question)
    else:
        result = answer_student_question(db, student, question)
    result["orchestrator"] = {
        "selected_agent": selected,
        "executed_agent": result.get("agent", selected),
        "execution_mode": "deterministic",
        "llm_used": False,
    }
    return result
