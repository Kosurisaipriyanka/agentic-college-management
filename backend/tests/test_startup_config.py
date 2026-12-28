import pytest

from app.utils.startup_config import should_auto_create_tables, validate_startup_schema_mode


@pytest.mark.parametrize("value", ["true", "TRUE", "1", "yes", "on", None])
def test_auto_create_tables_enabled_for_local_default_and_truthy_values(value):
    assert should_auto_create_tables(value) is True


@pytest.mark.parametrize("value", ["false", "FALSE", "0", "no", "off"])
def test_auto_create_tables_can_be_disabled_for_production(value):
    assert should_auto_create_tables(value) is False


def test_auto_create_tables_rejects_ambiguous_values():
    with pytest.raises(RuntimeError):
        should_auto_create_tables("sometimes")


@pytest.mark.parametrize("environment", ["production", "prod", "PRODUCTION"])
def test_production_rejects_automatic_table_creation(environment):
    with pytest.raises(RuntimeError, match="AUTO_CREATE_TABLES must be false"):
        validate_startup_schema_mode(environment, True)


def test_production_accepts_migrations_managed_schema():
    validate_startup_schema_mode("production", False)


def test_development_and_test_can_use_automatic_table_creation():
    validate_startup_schema_mode("development", True)
    validate_startup_schema_mode("test", True)


def test_unknown_application_environment_is_rejected():
    with pytest.raises(RuntimeError, match="APP_ENV"):
        validate_startup_schema_mode("staging-ish", False)
