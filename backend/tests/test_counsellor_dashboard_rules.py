from app.routes.counsellor import get_status


def test_counsellor_attendance_status_boundaries():
    assert get_status(None) == "NO DATA"
    assert get_status(74.99) == "ALERT"
    assert get_status(75) == "NEEDS ATTENTION"
    assert get_status(85) == "NEEDS ATTENTION"
    assert get_status(85.01) == "GOOD"
