"""Readiness checks for dependencies required by the API."""


from sqlalchemy import text


def database_is_ready(engine) -> bool:
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return True
    except Exception:
        return False
