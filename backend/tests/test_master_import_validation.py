import pytest

from app.routes.master_import_preview import _validate_master_attendance_values


def test_master_attendance_accepts_finite_whole_counts_and_source_percentage():
    assert _validate_master_attendance_values("10", "8", "75.5") == (10.0, 8.0, 75.5)


@pytest.mark.parametrize(
    ("conducted", "attended", "percentage"),
    [
        ("nan", "8", "80"),
        ("10", "inf", "80"),
        ("10", "8", "nan"),
        ("10.5", "8", "80"),
        ("10", "8.5", "80"),
        ("10", "11", "80"),
        ("10", "8", "100.1"),
    ],
)
def test_master_attendance_rejects_invalid_values(conducted, attended, percentage):
    with pytest.raises(ValueError):
        _validate_master_attendance_values(conducted, attended, percentage)
