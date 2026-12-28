from sqlalchemy import Column, Integer, MetaData, String, Table, create_engine

from scripts.audit_database_schema import audit_schema


def test_schema_audit_reports_missing_and_unexpected_tables_and_columns():
    engine = create_engine("sqlite:///:memory:")
    metadata = MetaData()
    Table("expected_table", metadata,
          Column("id", Integer, primary_key=True),
          Column("expected_name", String))
    metadata.create_all(engine)

    with engine.begin() as connection:
        connection.exec_driver_sql("ALTER TABLE expected_table ADD COLUMN legacy_name TEXT")
        connection.exec_driver_sql("CREATE TABLE legacy_table (id INTEGER PRIMARY KEY)")

    # Metadata expects an additional table and column absent from the actual DB.
    Table("missing_table", metadata, Column("id", Integer, primary_key=True))
    report = audit_schema(engine, metadata)

    assert report["missing_tables"] == ["missing_table"]
    assert report["unexpected_tables"] == ["legacy_table"]
    assert report["missing_columns"] == {}
    assert report["unexpected_columns"] == {"expected_table": ["legacy_name"]}


def test_schema_audit_reports_missing_column():
    engine = create_engine("sqlite:///:memory:")
    expected = MetaData()
    Table("sample", expected, Column("id", Integer, primary_key=True), Column("name", String))
    actual = MetaData()
    Table("sample", actual, Column("id", Integer, primary_key=True))
    actual.create_all(engine)

    report = audit_schema(engine, expected)
    assert report["missing_columns"] == {"sample": ["name"]}


def test_schema_audit_reports_type_nullability_and_primary_key_differences():
    engine = create_engine("sqlite:///:memory:")
    expected = MetaData()
    Table(
        "sample", expected,
        Column("id", Integer, primary_key=True),
        Column("name", String, nullable=False),
    )
    actual = MetaData()
    Table(
        "sample", actual,
        Column("id", String, primary_key=True),
        Column("name", String, nullable=True),
    )
    actual.create_all(engine)

    report = audit_schema(engine, expected)
    assert "sample" in report["column_definition_differences"]
    assert "id" in report["column_definition_differences"]["sample"]
    assert "name" in report["column_definition_differences"]["sample"]


def test_schema_audit_reports_missing_foreign_key_index_and_unique_constraint():
    engine = create_engine("sqlite:///:memory:")
    expected = MetaData()
    parent = Table("parent", expected, Column("id", Integer, primary_key=True))
    Table(
        "child", expected,
        Column("id", Integer, primary_key=True),
        Column("parent_id", Integer),
        Column("code", String),
        __import__("sqlalchemy").ForeignKeyConstraint(["parent_id"], ["parent.id"]),
        __import__("sqlalchemy").UniqueConstraint("code", name="uq_child_code"),
        __import__("sqlalchemy").Index("ix_child_parent_id", "parent_id"),
    )
    actual = MetaData()
    Table("parent", actual, Column("id", Integer, primary_key=True))
    Table(
        "child", actual,
        Column("id", Integer, primary_key=True),
        Column("parent_id", Integer),
        Column("code", String),
    )
    actual.create_all(engine)

    report = audit_schema(engine, expected)
    assert "child" in report["missing_foreign_keys"]
    assert "child" in report["missing_indexes"]
    assert "child" in report["unique_constraint_differences"]
