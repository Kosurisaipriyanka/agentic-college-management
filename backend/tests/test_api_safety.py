import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.main import app
from app.routes.marks import MarksRequest


client = TestClient(app)


def test_health_endpoint_reports_healthy():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "healthy"}


def test_development_seed_routes_are_disabled_by_default():
    response = client.post("/test-data/student", json={
        "student_uni_id": "TEST001",
        "name": "Test Student",
        "department": "IoT",
        "year": 1,
    })
    assert response.status_code == 404


def test_student_import_requires_authentication():
    response = client.post(
        "/students/import",
        files={"file": ("students.csv", b"student_uni_id,name,department,year\n1,A,IoT,1", "text/csv")},
    )
    assert response.status_code in (401, 403)


def test_marks_request_rejects_zero_maximum():
    with pytest.raises(ValidationError):
        MarksRequest(
            student_id="STU001",
            coursecode="IOT101",
            exam_type="Midterm",
            marks_obtained=0,
            max_marks=0,
        )


def test_marks_request_rejects_negative_or_non_finite_scores():
    with pytest.raises(ValidationError):
        MarksRequest(
            student_id="STU001",
            coursecode="IOT101",
            exam_type="Midterm",
            marks_obtained=-1,
            max_marks=100,
        )
    with pytest.raises(ValidationError):
        MarksRequest(
            student_id="STU001",
            coursecode="IOT101",
            exam_type="Midterm",
            marks_obtained=float("nan"),
            max_marks=100,
        )
