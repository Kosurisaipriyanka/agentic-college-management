from app.database import normalize_database_url


def test_normalize_supabase_postgres_scheme_for_psycopg3():
    assert normalize_database_url("postgres://user:pass@db.example:5432/postgres") == (
        "postgresql+psycopg://user:pass@db.example:5432/postgres"
    )


def test_normalize_postgresql_scheme_for_psycopg3():
    assert normalize_database_url("postgresql://user:pass@db.example:5432/postgres") == (
        "postgresql+psycopg://user:pass@db.example:5432/postgres"
    )


def test_keep_explicit_psycopg_scheme():
    url = "postgresql+psycopg://user:pass@db.example:5432/postgres"
    assert normalize_database_url(url) == url


def test_keep_sqlite_url():
    url = "sqlite:///./college.db"
    assert normalize_database_url(url) == url


def test_trim_database_url_whitespace():
    assert normalize_database_url("  postgresql://db  ") == "postgresql+psycopg://db"
