from types import SimpleNamespace

from app.models.counsellor import Counsellor
from app.models.user import User
from app.utils import auth_utils


class Query:
    def __init__(self, value):
        self.value = value

    def filter(self, *_args, **_kwargs):
        return self

    def first(self):
        return self.value


class FakeDB:
    def __init__(self, user, counsellor):
        self.values = [user, counsellor]

    def query(self, _model):
        return Query(self.values.pop(0))

    def close(self):
        pass


def test_authenticated_user_resolves_secondary_counsellor_role_from_database(monkeypatch):
    user = SimpleNamespace(id=12, user_id="PARENT12", role="parent", must_change_password=False)
    counsellor = SimpleNamespace(id=3, user_id=12)
    monkeypatch.setattr(auth_utils.jwt, "decode", lambda *_args, **_kwargs: {"user_id": "PARENT12"})
    monkeypatch.setattr(auth_utils, "SessionLocal", lambda: FakeDB(user, counsellor))

    actor = auth_utils.get_authenticated_user(
        SimpleNamespace(credentials="valid-test-token")
    )

    assert actor["role"] == "parent"
    assert actor["roles"] == ["parent", "counsellor"]


def test_authenticated_user_does_not_grant_missing_secondary_counsellor_role(monkeypatch):
    user = SimpleNamespace(id=12, user_id="PARENT12", role="parent", must_change_password=False)
    monkeypatch.setattr(auth_utils.jwt, "decode", lambda *_args, **_kwargs: {"user_id": "PARENT12"})
    monkeypatch.setattr(auth_utils, "SessionLocal", lambda: FakeDB(user, None))

    actor = auth_utils.get_authenticated_user(
        SimpleNamespace(credentials="valid-test-token")
    )

    assert actor["roles"] == ["parent"]
    assert "counsellor" not in actor["roles"]
