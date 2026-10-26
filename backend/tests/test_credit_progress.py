from types import SimpleNamespace

from app.routes.credit_progress import credit_payload, REQUIRED_CREDITS


def test_unverified_credit_progress_does_not_guess_values():
    result = credit_payload(None)
    assert result["status"] == "PENDING_VERIFICATION"
    assert result["required_credits"] is None
    assert result["completed_credits"] is None
    assert result["progress_percentage"] is None


def test_regular_credit_progress():
    record = SimpleNamespace(
        program_type="REGULAR",
        completed_credits=100,
        updated_at=None
    )
    result = credit_payload(record)
    assert result["required_credits"] == 165
    assert result["remaining_credits"] == 65
    assert result["progress_percentage"] == 60.61
    assert result["status"] == "VERIFIED"


def test_honors_credit_progress_caps_at_100_percent():
    record = SimpleNamespace(
        program_type="HONORS",
        completed_credits=185,
        updated_at=None
    )
    result = credit_payload(record)
    assert result["required_credits"] == 185
    assert result["remaining_credits"] == 0
    assert result["progress_percentage"] == 100
