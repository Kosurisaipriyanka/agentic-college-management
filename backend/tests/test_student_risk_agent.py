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


def test_risk_agent_excludes_invalid_attendance_rows_from_risk_signals():
    student = SimpleNamespace(id=5, student_id="STU5")
    rows = [
        SimpleNamespace(classes_conducted=100, classes_attended=90, subject_id=1),
        SimpleNamespace(classes_conducted=10, classes_attended=15, subject_id=2),
        SimpleNamespace(classes_conducted=0, classes_attended=0, subject_id=3),
        SimpleNamespace(classes_conducted=-5, classes_attended=0, subject_id=4),
    ]
    result = assess_student_risk(DB({
        Attendance: rows,
        BacklogHistory: [],
        CreditProgress: None,
    }), student)

    assert result["attendance_status"] == "GOOD"
    assert result["valid_subject_count"] == 1
    assert not any(
        signal["type"] in {"ATTENDANCE_ALERT", "ATTENDANCE_MODERATE"}
        for signal in result["signals"]
    )


def test_risk_agent_reports_no_data_when_all_attendance_rows_are_invalid():
    student = SimpleNamespace(id=5, student_id="STU5")
    rows = [
        SimpleNamespace(classes_conducted=0, classes_attended=0, subject_id=1),
        SimpleNamespace(classes_conducted=10, classes_attended=11, subject_id=2),
    ]
    result = assess_student_risk(DB({
        Attendance: rows,
        BacklogHistory: [],
        CreditProgress: None,
    }), student)

    assert result["attendance_status"] == "NO DATA"
    assert result["valid_subject_count"] == 0
    assert any(signal["type"] == "ATTENDANCE_NO_DATA" for signal in result["signals"])
