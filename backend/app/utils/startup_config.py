"""Application startup configuration helpers."""


def should_auto_create_tables(raw_value: str | None) -> bool:
    """Allow legacy local development while requiring explicit production opt-out."""
    value = (raw_value if raw_value is not None else "true").strip().lower()
    if value in {"1", "true", "yes", "on"}:
        return True
    if value in {"0", "false", "no", "off"}:
        return False
    raise RuntimeError("AUTO_CREATE_TABLES must be true or false")
