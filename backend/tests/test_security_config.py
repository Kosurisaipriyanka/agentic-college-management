import pytest

from app.utils.security_config import validate_jwt_secret


def test_jwt_secret_accepts_long_random_value():
    secret = "a" * 48
    assert validate_jwt_secret(secret) == secret


@pytest.mark.parametrize("secret", [None, "", "short", "replace-with-a-long-random-secret", "change-me-" + "x" * 40])
def test_jwt_secret_rejects_missing_short_or_placeholder_values(secret):
    with pytest.raises(RuntimeError):
        validate_jwt_secret(secret)
