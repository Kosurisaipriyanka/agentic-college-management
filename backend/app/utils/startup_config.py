"""Application startup configuration helpers."""


def should_auto_create_tables(raw_value: str | None) -> bool:
    """Allow legacy local development while requiring explicit production opt-out."""
    value = (raw_value if raw_value is not None else "true").strip().lower()
    if value in {"1", "true", "yes", "on"}:
        return True
    if value in {"0", "false", "no", "off"}:
        return False
    raise RuntimeError("AUTO_CREATE_TABLES must be true or false")


def validate_startup_schema_mode(environment: str | None, auto_create: bool) -> None:
    """Prevent accidental create_all() usage in production environments."""
    mode = (environment or "development").strip().lower()
    if mode in {"production", "prod"} and auto_create:
        raise RuntimeError(
            "AUTO_CREATE_TABLES must be false in production. Apply reviewed Alembic migrations explicitly."
        )
    if mode not in {"development", "dev", "test", "testing", "production", "prod"}:
        raise RuntimeError("APP_ENV must be development, test, or production")
