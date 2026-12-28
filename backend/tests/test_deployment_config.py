import pytest

from app.utils.deployment_config import parse_cors_origins


def test_cors_origins_trims_deduplicates_and_ignores_empty_values():
    assert parse_cors_origins(" https://app.example.com/,,https://admin.example.com,https://app.example.com ") == [
        "https://app.example.com", "https://admin.example.com"
    ]


def test_cors_origins_allows_empty_configuration_for_native_clients():
    assert parse_cors_origins(None) == []
    assert parse_cors_origins(" , ") == []


@pytest.mark.parametrize("value", [
    "*",
    "https://example.com/path",
    "https://user:pass@example.com",
    "ftp://example.com",
    "not-a-url",
])
def test_cors_origins_rejects_wildcards_and_invalid_origins(value):
    with pytest.raises(RuntimeError):
        parse_cors_origins(value)
