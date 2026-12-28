from sqlalchemy import Column, Integer, MetaData, String, Table, create_engine

from scripts.audit_database_schema import audit_schema


def test_schema_audit_reports_missing_table_and_column_without_mutating_database(tmp_path):
    database_path = tmp_path / "audit.sqlite"
    engine = create_engine(f"sqlite:///{database_path}")
    actual_metadata = MetaData()
    Table("students", actual_metadata, Column("id", Integer, primary_key=True))
    actual_metadata.create_all(engine)

    expected_metadata = MetaData()
    Table(
        "students",
        expected_metadata,
        Column("id", Integer, primary_key=True),
        Column("registration_number", String, nullable=False),
    )
    Table(
        "attendance",
        expected_metadata,
        Column("id", Integer, primary_key=True),
    )

    report = audit_schema(engine, expected_metadata)

    assert report["missing_tables"] == ["attendance"]
    assert report["missing_columns"] == {"students": ["registration_number"]}
    assert report["unexpected_tables"] == []
    assert set(engine.dialect.get_table_names(engine.connect())) == {"students"}
    engine.dispose()


def test_schema_audit_reports_matching_schema(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'matching.sqlite'}")
    metadata = MetaData()
    Table("sample", metadata, Column("id", Integer, primary_key=True))
    metadata.create_all(engine)

    report = audit_schema(engine, metadata)

    assert all(value == {} or value == [] for value in report.values())
    engine.dispose()
