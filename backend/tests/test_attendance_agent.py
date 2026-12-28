from app.agents.attendance_agent import status, draft_parent_message, build_attendance_summary


def test_attendance_thresholds():
    assert status(85.01) == "GOOD"
    assert status(85) == "NEEDS ATTENTION"
    assert status(84.99) == "NEEDS ATTENTION"
    assert status(75) == "NEEDS ATTENTION"
    assert status(74.99) == "ALERT"


def test_agent_uses_rule_fallback_when_ollama_is_unavailable(monkeypatch):
    import app.agents.attendance_agent as agent

    def fail(*args, **kwargs):
        raise agent.requests.ConnectionError("not running")

    monkeypatch.setattr(agent.requests, "post", fail)
    summary = {
        "student_id": "2300100001", "student_name": "Sample Student",
        "overall_attendance": 72.5,
        "subjects": [{"subject_name": "IoT Basics", "attendance_percentage": 72.5}]
    }
    result = draft_parent_message(summary)
    assert result["source"] == "rule_based_fallback"
    assert "72.5%" in result["draft"]
    assert "IoT Basics" in result["draft"]


def test_healthy_attendance_does_not_call_ollama(monkeypatch):
    import app.agents.attendance_agent as agent

    def unexpected_call(*args, **kwargs):
        raise AssertionError("LLM should not be called for healthy attendance")

    monkeypatch.setattr(agent.requests, "post", unexpected_call)
    summary = {
        "student_id": "2300100001", "student_name": "Sample Student",
        "overall_attendance": 92.0,
        "subjects": [{"subject_name": "IoT Basics", "attendance_percentage": 92.0}]
    }
    result = draft_parent_message(summary)
    assert result["source"] == "rule_based"
    assert "92.0%" in result["draft"]


def test_llm_request_uses_small_model_and_bounded_generation(monkeypatch):
    import app.agents.attendance_agent as agent

    class FakeResponse:
        def raise_for_status(self):
            pass

        def json(self):
            return {"response": "Please review your student's attendance."}

    calls = {}

    def fake_post(url, **kwargs):
        calls.update(kwargs)
        return FakeResponse()

    monkeypatch.setattr(agent.requests, "post", fake_post)
    summary = {
        "student_id": "2300100001", "student_name": "Sample Student",
        "overall_attendance": 72.5,
        "subjects": [{"subject_name": "IoT Basics", "attendance_percentage": 72.5}]
    }
    result = draft_parent_message(summary)
    assert result["source"] == "ollama"
    assert calls["json"]["model"] == "qwen2.5:1.5b"
    assert calls["json"]["options"]["num_predict"] == 128
    assert calls["json"]["options"]["temperature"] == 0.1
    assert calls["timeout"] == 12


def test_exactly_85_percent_triggers_parent_message_review(monkeypatch):
    import app.agents.attendance_agent as agent

    calls = []

    class FakeResponse:
        def raise_for_status(self):
            pass

        def json(self):
            return {"response": "Please review the attendance."}

    def fake_post(url, **kwargs):
        calls.append(kwargs)
        return FakeResponse()

    monkeypatch.setattr(agent.requests, "post", fake_post)
    summary = {
        "student_id": "2300100001", "student_name": "Sample Student",
        "overall_attendance": 85.0,
        "subjects": [{"subject_name": "IoT Basics", "attendance_percentage": 85.0}]
    }
    result = draft_parent_message(summary)
    assert result["source"] == "ollama"
    assert len(calls) == 1



def test_agent_status_boundaries_and_missing_data():
    assert status(74.99) == "ALERT"
    assert status(75.0) == "MODERATE"
    assert status(85.0) == "MODERATE"
    assert status(85.01) == "GOOD"
    assert status(None) == "NO DATA"


def test_agent_summary_uses_weighted_class_counts_not_stored_percentages():
    from types import SimpleNamespace
    from app.models.user import User
    from app.models.attendance import Attendance
    from app.models.subject import Subject

    student = SimpleNamespace(id=1, user_id=10, student_id="S1", year=3)
    user = SimpleNamespace(name="Test Student")
    records = [
        SimpleNamespace(subject_id=101, classes_conducted=10, classes_attended=9, percentage=50.0),
        SimpleNamespace(subject_id=102, classes_conducted=30, classes_attended=15, percentage=99.0),
        SimpleNamespace(subject_id=103, classes_conducted=0, classes_attended=0, percentage=100.0),
    ]
    subjects = {
        101: SimpleNamespace(code="A", name="Subject A"),
        102: SimpleNamespace(code="B", name="Subject B"),
        103: SimpleNamespace(code="C", name="Subject C"),
    }

    class Query:
        def __init__(self, value):
            self.value = value

        def filter(self, *_args, **_kwargs):
            return self

        def first(self):
            return self.value

        def all(self):
            return self.value

    class DB:
        def query(self, model):
            if model is User:
                return Query(user)
            if model is Attendance:
                return Query(records)
            if model is Subject:
                # Subject lookups occur in the same order as attendance records.
                return Query(subjects[subject_lookup[0]])

    subject_lookup = []
    original_query = DB.query

    def query_with_subject_order(self, model):
        if model is Subject:
            subject_lookup.append(None)
            subject_lookup[-1] = records[len(subject_lookup) - 1].subject_id
            return Query(subjects[subject_lookup[-1]])
        return original_query(self, model)

    db = DB()
    db.query = query_with_subject_order.__get__(db, DB)
    result = build_attendance_summary(db, student)

    assert result["overall_attendance"] == 60.0
    assert result["classes_conducted"] == 40
    assert result["classes_attended"] == 24
    assert result["subjects"][0]["attendance_percentage"] == 50.0
    assert result["subjects"][1]["attendance_percentage"] == 90.0
    assert result["subjects"][2]["attendance_percentage"] is None
    assert result["subjects"][2]["status"] == "NO DATA"


def test_agent_summary_returns_no_data_instead_of_zero_when_no_valid_classes():
    from types import SimpleNamespace
    from app.models.user import User
    from app.models.attendance import Attendance

    student = SimpleNamespace(id=1, user_id=10, student_id="S1", year=3)

    class Query:
        def __init__(self, value):
            self.value = value

        def filter(self, *_args, **_kwargs):
            return self

        def first(self):
            return self.value

        def all(self):
            return self.value

    class DB:
        def query(self, model):
            return Query(SimpleNamespace(name="Test Student") if model is User else [])

    result = build_attendance_summary(DB(), student)
    assert result["overall_attendance"] is None
    assert result["overall_status"] == "NO DATA"
