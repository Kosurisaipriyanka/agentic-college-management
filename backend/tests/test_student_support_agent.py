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
