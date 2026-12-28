from types import SimpleNamespace

from app.agents.student_risk_agent import assess_student_risk
from app.models.attendance import Attendance
from app.models.backlog_history import BacklogHistory
from app.models.credit_progress import CreditProgress


class Query:
    def __init__(self, value): self.value = value
    def filter(self, *_args, **_kwargs): return self
    def all(self): return self.value if isinstance(self.value, list) else []
    def first(self): return self.value


class DB:
    def __init__(self, values): self.values = values
    def query(self, model): return Query(self.values.get(model))


def test_risk_agent_reports_attendance_and_unverified_credit_without_guessing():
    student = SimpleNamespace(id=5, student_id="STU5")
    rows = [SimpleNamespace(classes_conducted=100, classes_attended=70, subject_id=1)]
    result = assess_student_risk(DB({
        Attendance: rows,
        BacklogHistory: [],
        CreditProgress: None,
    }), student)
    assert result["attendance_status"] == "ALERT"
    assert result["verified_active_backlog_count"] == 0
    assert {signal["type"] for signal in result["signals"]} == {
        "ATTENDANCE_ALERT", "CREDIT_PROGRESS_UNVERIFIED"
    }


def test_risk_agent_counts_only_verified_active_backlogs():
    student = SimpleNamespace(id=5, student_id="STU5")
    backlog = SimpleNamespace(is_verified=True, status="ACTIVE")
    unverified = SimpleNamespace(is_verified=False, status="ACTIVE")
    cleared = SimpleNamespace(is_verified=True, status="CLEARED")
    result = assess_student_risk(DB({
        Attendance: [],
        BacklogHistory: [backlog, unverified, cleared],
        CreditProgress: None,
    }), student)
    assert result["verified_active_backlog_count"] == 1
    assert any(signal["type"] == "VERIFIED_ACTIVE_BACKLOG" for signal in result["signals"])
