from fastapi.testclient import TestClient


def test_application_rejects_plaintext_legacy_passwords(monkeypatch):
    from app.routes import auth

    class FakeUser:
        user_id = "TEST123"
        password_hash = "temporary_password"
        role = "student"
        name = "Test Student"

    class FakeQuery:
        def filter(self, *_args, **_kwargs):
            return self
        def first(self):
            return FakeUser()

    class FakeDB:
        def query(self, *_args, **_kwargs):
            return FakeQuery()
        def close(self):
            pass

    monkeypatch.setattr(auth, "SessionLocal", lambda: FakeDB())
    client = TestClient(__import__("app.main", fromlist=["app"]).app)
    response = client.post("/auth/login", json={"user_id": "TEST123", "password": "temporary_password"})
    assert response.status_code == 401
    assert "password reset" in response.json()["detail"].lower()
