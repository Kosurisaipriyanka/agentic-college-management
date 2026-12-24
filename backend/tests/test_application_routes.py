import os

os.environ.setdefault("JWT_SECRET_KEY", "test-secret-not-for-production")
os.environ.setdefault("DATABASE_URL", "sqlite:///./route-test.db")


def test_application_imports_and_exposes_core_routes():
    from app.main import app

    paths = set(app.openapi()["paths"])
    assert "/auth/login" in paths
    assert "/student/dashboard" in paths
    assert "/parent/dashboard" in paths
    parent_dashboard = app.openapi()["paths"]["/parent/dashboard"]["get"]
    assert any(parameter["name"] == "student_id" and parameter["in"] == "query" for parameter in parent_dashboard["parameters"])
    assert "/counsellor/dashboard" in paths
    assert "/hod/dashboard" in paths
    assert "/credits/{registration_number}" in paths
    assert "/academics/me" in paths
    assert "/academics/students/{student_id}" in paths
    assert "/parent/children" in paths
    assert "/hod/academics/imports/registrations/preview" in paths
    assert "/hod/academics/imports/src-registrations/preview" in paths
    assert "/hod/academics/imports/src-registrations/{batch_id}/approve" in paths
    assert "/hod/academics/imports/marks/preview" in paths
    assert "/hod/academics/imports/marks/{batch_id}/approve" in paths
    assert "/hod/academics/imports/{batch_id}/approve" in paths
    assert "/hod/academics/dashboard" in paths
    assert "/hod/academics/result-registration-reconciliation" in paths
    assert "/hod/academics/history/{student_id}" in paths
    assert "/hod/academics/history/backlogs" in paths
    assert "/hod/academics/history/detentions" in paths
    assert "/hod/academics/history/{event_type}/{event_id}/verify" in paths
    assert "/hod/academics/courses" in paths
    assert "/hod/academics/courses/{course_id}" in paths
    assert "/hod/academics/courses/{course_id}/archive" in paths
    assert "/agent/drafts/pending" in paths
    assert "/agent/drafts/{draft_id}/approve" in paths
    assert "/hod/import-students" in paths
    assert "/hod/import-subjects" in paths
    assert "/test-data/create-user" not in paths
    assert "/students/import" not in paths
    assert not any(path.startswith("/marks") for path in paths)
