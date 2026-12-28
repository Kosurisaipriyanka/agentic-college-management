from app.agents.orchestrator_agent import select_agent


def test_orchestrator_routes_attendance_questions():
    assert select_agent("What is my attendance percentage?") == "student_support"


def test_orchestrator_routes_credit_and_result_questions():
    assert select_agent("How many credits are completed?") == "student_support"
    assert select_agent("Show my grades and results") == "student_support"


def test_orchestrator_routes_profile_questions_and_general_fallback():
    assert select_agent("What is my current semester?") == "student_support"
    assert select_agent("Hello, can you help?") == "student_support"


def test_orchestrator_routes_explicit_learning_requests_to_course_tutor():
    assert select_agent("Help me study Introduction to IoT") == "course_tutor"
    assert select_agent("Explain this course and its syllabus") == "course_tutor"
    assert select_agent("Create a study plan for revision") == "course_tutor"


def test_orchestrator_executes_the_selected_course_tutor(monkeypatch):
    from app.agents import orchestrator_agent

    monkeypatch.setattr(
        orchestrator_agent,
        "build_course_learning_guidance",
        lambda _db, _student, _question: {
            "agent": "course_tutor", "answer": "Grounded course guidance", "grounded": True,
        },
    )
    result = orchestrator_agent.orchestrate_student_question(
        None, object(), "Help me study Introduction to IoT"
    )
    assert result["orchestrator"]["selected_agent"] == "course_tutor"
    assert result["orchestrator"]["executed_agent"] == "course_tutor"
    assert result["orchestrator"]["llm_used"] is False


def test_orchestrator_keeps_general_questions_on_student_support(monkeypatch):
    from app.agents import orchestrator_agent

    monkeypatch.setattr(
        orchestrator_agent,
        "answer_student_question",
        lambda _db, _student, _question: {
            "agent": "student_support", "answer": "Supported topics", "grounded": True,
        },
    )
    result = orchestrator_agent.orchestrate_student_question(None, object(), "Hello")
    assert result["orchestrator"]["selected_agent"] == "student_support"
    assert result["orchestrator"]["executed_agent"] == "student_support"


def test_orchestrator_reports_intent_separately_from_executed_agent(monkeypatch):
    from app.agents import orchestrator_agent

    monkeypatch.setattr(
        orchestrator_agent,
        "answer_student_question",
        lambda _db, _student, _question: {
            "agent": "student_support", "answer": "Attendance facts", "grounded": True,
        },
    )
    result = orchestrator_agent.orchestrate_student_question(
        None, object(), "What is my attendance percentage?"
    )
    assert result["orchestrator"]["intent"] == "attendance"
    assert result["orchestrator"]["selected_agent"] == "student_support"
    assert result["orchestrator"]["executed_agent"] == "student_support"
    assert result["orchestrator"]["dispatch_verified"] is True
