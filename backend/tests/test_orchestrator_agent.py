from app.agents.orchestrator_agent import select_agent


def test_orchestrator_routes_attendance_questions():
    assert select_agent("What is my attendance percentage?") == "attendance"


def test_orchestrator_routes_credit_and_result_questions():
    assert select_agent("How many credits are completed?") == "academic_records"
    assert select_agent("Show my grades and results") == "academic_records"


def test_orchestrator_routes_profile_questions_and_general_fallback():
    assert select_agent("What is my current semester?") == "academic_profile"
    assert select_agent("Hello, can you help?") == "student_support"
