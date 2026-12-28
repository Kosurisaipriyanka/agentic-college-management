from app.services.health_service import database_is_ready


class FakeConnection:
    def __init__(self, should_fail=False):
        self.should_fail = should_fail

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def execute(self, _statement):
        if self.should_fail:
            raise RuntimeError("database unavailable")


class FakeEngine:
    def __init__(self, should_fail=False):
        self.should_fail = should_fail

    def connect(self):
        return FakeConnection(self.should_fail)


def test_database_readiness_returns_true_when_query_succeeds():
    assert database_is_ready(FakeEngine()) is True


def test_database_readiness_returns_false_when_database_is_unavailable():
    assert database_is_ready(FakeEngine(should_fail=True)) is False
