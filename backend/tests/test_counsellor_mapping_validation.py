import pandas as pd
import pytest

from app.routes.counsellor_mapping_import import _validate_mapping_dataframe


def test_counsellor_mapping_rejects_empty_worksheet():
    frame = pd.DataFrame(columns=[
        "student_id", "counsellor_name", "counsellor_employee_id"
    ])
    with pytest.raises(ValueError, match="no student assignments"):
        _validate_mapping_dataframe(frame)


def test_counsellor_mapping_requires_all_columns():
    frame = pd.DataFrame(columns=["student_id", "counsellor_name"])
    with pytest.raises(ValueError, match="counsellor_employee_id"):
        _validate_mapping_dataframe(frame)


def test_counsellor_mapping_accepts_required_columns_and_rows():
    frame = pd.DataFrame([{
        "student_id": "2300100001",
        "counsellor_name": "Sample Counsellor",
        "counsellor_employee_id": "1234",
    }])
    _validate_mapping_dataframe(frame)



def test_counsellor_mapping_rejects_whitespace_only_rows():
    frame = pd.DataFrame([{
        "student_id": " ",
        "counsellor_name": "   ",
        "counsellor_employee_id": "",
    }])
    with pytest.raises(ValueError, match="no student assignments"):
        _validate_mapping_dataframe(frame)
