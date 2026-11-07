import os

os.environ.setdefault("JWT_SECRET_KEY", "test-secret-not-for-production")
os.environ.setdefault("DATABASE_URL", "sqlite:///./route-test.db")

from fastapi.testclient import TestClient


def test_application_imports_and_exposes_core_routes():
    from app.main import app

    paths = set(app.openapi()["paths"])
    assert "/auth/login" in paths
    assert "/student/dashboard" in paths
    assert "/parent/dashboard" in paths
    assert "/counsellor/dashboard" in paths
    assert "/hod/dashboard" in paths
    assert "/credits/{registration_number}" in paths
    assert "/agent/drafts/pending" in paths
    assert "/agent/drafts/{draft_id}/approve" in paths
    assert "/hod/import-students" in paths
    assert "/hod/import-subjects" in paths
    assert "/test-data/create-user" not in paths
    assert "/students/import" not in paths
    assert not any(path.startswith("/marks") for path in paths)


def test_auth_login_cors_preflight_allows_flutter_web_origin_and_headers():
    from app.main import app

    with TestClient(app) as client:
        response = client.options(
            "/auth/login",
            headers={
                "Origin": "http://localhost:63502",
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "authorization,content-type",
            },
        )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:63502"
    assert response.headers["access-control-allow-credentials"] == "true"
    assert "POST" in response.headers["access-control-allow-methods"]
    allowed_headers = response.headers["access-control-allow-headers"].lower()
    assert "authorization" in allowed_headers
    assert "content-type" in allowed_headers


def test_auth_login_cors_preflight_allows_loopback_dev_host_and_dynamic_port():
    from app.main import app

    with TestClient(app) as client:
        response = client.options(
            "/auth/login",
            headers={
                "Origin": "http://127.0.0.1:49152",
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "content-type",
            },
        )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://127.0.0.1:49152"


def test_auth_login_cors_preflight_rejects_untrusted_origin():
    from app.main import app

    with TestClient(app) as client:
        response = client.options(
            "/auth/login",
            headers={
                "Origin": "https://example.com",
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "content-type",
            },
        )

    assert response.status_code == 400
