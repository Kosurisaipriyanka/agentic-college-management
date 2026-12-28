import math
import pytest

from app.services.academic_import_service import validate_mark_values


def test_marks_import_accepts_valid_numeric_values():
    assert validate_mark_values("18.5", "20") == (18.5, 20.0)


@pytest.mark.parametrize(
    ("obtained", "maximum"),
    [
        ("nan", "20"),
        ("18", "inf"),
        ("-inf", "20"),
        ("21", "20"),
        ("-1", "20"),
        ("10", "0"),
    ],
)
def test_marks_import_rejects_non_finite_or_out_of_range_values(obtained, maximum):
    with pytest.raises(ValueError):
        validate_mark_values(obtained, maximum)


def test_marks_import_rejects_non_numeric_values():
    with pytest.raises(ValueError):
        validate_mark_values("not-a-mark", "20")
