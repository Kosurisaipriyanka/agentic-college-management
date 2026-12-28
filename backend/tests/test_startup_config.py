import pytest

from app.utils.startup_config import should_auto_create_tables


@pytest.mark.parametrize("value", ["true", "TRUE", "1", "yes", "on", None])
def test_auto_create_tables_enabled_for_local_default_and_truthy_values(value):
    assert should_auto_create_tables(value) is True


@pytest.mark.parametrize("value", ["false", "FALSE", "0", "no", "off"])
def test_auto_create_tables_can_be_disabled_for_production(value):
    assert should_auto_create_tables(value) is False


def test_auto_create_tables_rejects_ambiguous_values():
    with pytest.raises(RuntimeError):
        should_auto_create_tables("sometimes")
