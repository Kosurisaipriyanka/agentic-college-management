"""Read-only comparison of live database tables/columns against ORM metadata.

Run from backend/: python scripts/audit_database_schema.py
This script never creates, alters, or deletes database objects.
"""
import sys

from sqlalchemy import inspect

from app.database import engine, Base
import app.models  # noqa: F401 - register every ORM model


def audit_schema(database_engine=engine, metadata=Base.metadata):
    inspector = inspect(database_engine)
    actual_tables = set(inspector.get_table_names())
    expected_tables = set(metadata.tables)
    missing_tables = sorted(expected_tables - actual_tables)
    unexpected_tables = sorted(actual_tables - expected_tables)
    missing_columns = {}
    unexpected_columns = {}

    for table_name in sorted(expected_tables & actual_tables):
        expected_columns = {column.name for column in metadata.tables[table_name].columns}
        actual_columns = {column["name"] for column in inspector.get_columns(table_name)}
        missing = sorted(expected_columns - actual_columns)
        unexpected = sorted(actual_columns - expected_columns)
        if missing:
            missing_columns[table_name] = missing
        if unexpected:
            unexpected_columns[table_name] = unexpected

    return {
        "missing_tables": missing_tables,
        "unexpected_tables": unexpected_tables,
        "missing_columns": missing_columns,
        "unexpected_columns": unexpected_columns,
    }


def main():
    report = audit_schema()
    print("READ-ONLY DATABASE SCHEMA AUDIT")
    print("No database changes were made.")
    for key, value in report.items():
        print(f"\n{key}:")
        print(value if value else "None")
    has_differences = any(bool(value) for value in report.values())
    print("\nResult:", "DIFFERENCES FOUND" if has_differences else "TABLE/COLUMN NAMES MATCH")
    return 1 if has_differences else 0


if __name__ == "__main__":
    sys.exit(main())
