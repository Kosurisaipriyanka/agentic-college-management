from types import SimpleNamespace
import json

from app.routes.credit_progress import credit_payload, REQUIRED_CREDITS, build_credit_audit_log


def test_unverified_credit_progress_does_not_guess_values():
    result = credit_payload(None)
    assert result["status"] == "PENDING_VERIFICATION"
    assert result["required_credits"] is None
    assert result["completed_credits"] is None
    assert result["progress_percentage"] is None


def test_regular_credit_progress():
    record = SimpleNamespace(program_type="REGULAR", completed_credits=100, updated_at=None)
    result = credit_payload(record)
    assert result["required_credits"] == 165
    assert result["remaining_credits"] == 65
    assert result["progress_percentage"] == 60.61
    assert result["status"] == "VERIFIED"


def test_honors_credit_progress_uses_master_prompt_requirement():
    record = SimpleNamespace(program_type="HONORS", completed_credits=190, updated_at=None)
    result = credit_payload(record)
    assert result["required_credits"] == 190
    assert result["remaining_credits"] == 0
    assert result["progress_percentage"] == 100


def test_honors_requirement_is_190_and_regular_is_165():
    assert REQUIRED_CREDITS == {"REGULAR": 165, "HONORS": 190}



def test_credit_progress_create_audit_captures_verified_values():
    record = SimpleNamespace(id=17, program_type="HONORS", completed_credits=120)
    audit = build_credit_audit_log(
        updater_id=4,
        record=record,
        student_registration="2300100001",
        before=None,
        required_credits=190,
    )
    assert audit.actor_user_id == 4
    assert audit.action == "CREATE"
    assert audit.entity_type == "STUDENT_CREDIT_PROGRESS"
    assert audit.entity_id == 17
    assert audit.before_json is None
    assert json.loads(audit.after_json) == {
        "student_id": "2300100001",
        "program_type": "HONORS",
        "completed_credits": 120,
        "required_credits": 190,
    }


def test_credit_progress_update_audit_preserves_before_and_after_values():
    record = SimpleNamespace(id=18, program_type="REGULAR", completed_credits=110)
    before = {"program_type": "REGULAR", "completed_credits": 100}
    audit = build_credit_audit_log(
        updater_id=5,
        record=record,
        student_registration="2300100002",
        before=before,
        required_credits=165,
    )
    assert audit.action == "UPDATE"
    assert json.loads(audit.before_json) == before
    assert json.loads(audit.after_json)["completed_credits"] == 110
    assert json.loads(audit.after_json)["required_credits"] == 165
