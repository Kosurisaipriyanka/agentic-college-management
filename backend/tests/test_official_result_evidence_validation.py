import pytest

from app.routes.official_result_evidence import _number


@pytest.mark.parametrize("value, expected", [
    ("0", 0.0),
    ("12", 12.0),
    (" 3.5 ", 3.5),
    ("", None),
    (None, None),
])
def test_number_accepts_finite_credit_values(value, expected):
    assert _number(value) == expected


@pytest.mark.parametrize("value", ["NaN", "nan", "Infinity", "-Infinity", "inf", "-inf"])
def test_number_rejects_non_finite_credit_values(value):
    with pytest.raises(ValueError, match="finite"):
        _number(value)


@pytest.mark.parametrize("value", ["abc", "1.2.3"])
def test_number_rejects_non_numeric_credit_values(value):
    with pytest.raises(ValueError, match="numeric"):
        _number(value)
