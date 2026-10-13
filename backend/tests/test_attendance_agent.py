from app.agents.attendance_agent import status, draft_parent_message

def test_attendance_thresholds():
    assert status(85) == "GOOD"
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
