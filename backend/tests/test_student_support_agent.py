from types import SimpleNamespace

from app.agents.student_support_agent import answer_student_question


class FakeQuery:
    def __init__(self, value):
        self.value = value

    def filter(self, *_args, **_kwargs):
        return self

    def first(self):
        return self.value

    def all(self):
        return self.value if isinstance(self.value, list) else []


class FakeDB:
    def __init__(self, values):
        self.values = values

    def query(self, model):
        return FakeQuery(self.values.get(model))


def test_unknown_question_returns_supported_topics_without_claiming_facts():
    result = answer_student_question(FakeDB({}), SimpleNamespace(id=1), "hello")
    assert result["topic"] == "general"
    assert result["grounded"] is True
    assert "attendance" in result["answer"].lower()


def test_credit_question_does_not_claim_unverified_credit_values(monkeypatch):
    from app.agents import student_support_agent

    monkeypatch.setattr(
        student_support_agent,
        "build_student_academic_record",
        lambda _db, _student: {"credits": {"status": "PENDING_VERIFICATION"}},
    )
    result = answer_student_question(FakeDB({}), SimpleNamespace(id=1), "How many credits have I completed?")
    assert result["topic"] == "credits"
    assert "not verified" in result["answer"].lower()
    assert result["grounded"] is True


def test_verified_credit_question_reports_only_persisted_values(monkeypatch):
    from app.agents import student_support_agent

    monkeypatch.setattr(
        student_support_agent,
        "build_student_academic_record",
        lambda _db, _student: {
            "credits": {"status": "VERIFIED", "completed_credits": 120, "required_credits": 165}
        },
    )
    result = answer_student_question(FakeDB({}), SimpleNamespace(id=1), "Show my credit progress")
    assert "120 out of 165" in result["answer"]
    assert result["source"] == "verified_credit_progress"


def test_profile_question_lists_only_available_fields(monkeypatch):
    from app.agents import student_support_agent

    monkeypatch.setattr(
        student_support_agent,
        "build_student_academic_record",
        lambda _db, _student: {
            "programme": "B.Tech",
            "current_semester": 6,
            "specialization": None,
            "department": "IoT",
            "study_year": 3,
        },
    )
    result = answer_student_question(FakeDB({}), SimpleNamespace(id=1), "Show my academic profile")
    assert "programme: B.Tech" in result["answer"]
    assert "current semester: 6" in result["answer"]
    assert "specialization" not in result["answer"]


def test_official_result_evidence_is_not_misrepresented_as_marks_or_backlogs(monkeypatch):
    from app.agents import student_support_agent

    monkeypatch.setattr(
        student_support_agent,
        "build_student_academic_record",
        lambda _db, _student: {
            "registered_courses": [{"course_code": "IOT101"}],
            "official_result_evidence": [{"course_code": "IOT101", "grade": "A"}],
            "backlog_history": [{"verified": False}],
            "data_completeness": {"marks_available": False},
        },
    )
    result = answer_student_question(FakeDB({}), SimpleNamespace(id=1), "Show my marks and results")
    assert "official result evidence" in result["answer"].lower()
    assert "not available" in result["answer"].lower()
    assert "not automatically treated as marks or backlog" in result["answer"].lower()
