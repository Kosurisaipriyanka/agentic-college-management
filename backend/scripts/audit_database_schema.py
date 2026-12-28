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
    missing_indexes = {}
    unexpected_indexes = {}
    missing_foreign_keys = {}
    unexpected_foreign_keys = {}
    column_definition_differences = {}
    primary_key_differences = {}
    unique_constraint_differences = {}

    for table_name in sorted(expected_tables & actual_tables):
        expected_columns = {column.name for column in metadata.tables[table_name].columns}
        actual_columns = {column["name"] for column in inspector.get_columns(table_name)}
        missing = sorted(expected_columns - actual_columns)
        unexpected = sorted(actual_columns - expected_columns)
        if missing:
            missing_columns[table_name] = missing
        if unexpected:
            unexpected_columns[table_name] = unexpected

        actual_column_map = {column["name"]: column for column in inspector.get_columns(table_name)}
        column_differences = {}
        for expected_column in metadata.tables[table_name].columns:
            actual_column = actual_column_map.get(expected_column.name)
            if actual_column is None:
                continue
            differences = []
            expected_type = expected_column.type.compile(dialect=database_engine.dialect)
            actual_type = actual_column["type"].compile(dialect=database_engine.dialect)
            if expected_type.lower() != actual_type.lower():
                differences.append(f"type: expected {expected_type}, actual {actual_type}")
            if bool(expected_column.nullable) != bool(actual_column.get("nullable")):
                differences.append(
                    f"nullable: expected {expected_column.nullable}, actual {actual_column.get('nullable')}"
                )
            if differences:
                column_differences[expected_column.name] = differences
        if column_differences:
            column_definition_differences[table_name] = column_differences

        expected_index_signatures = {
            (index.name, tuple(column.name for column in index.columns), bool(index.unique))
            for index in metadata.tables[table_name].indexes
        }
        actual_index_signatures = {
            (index.get("name"), tuple(index.get("column_names") or ()), bool(index.get("unique")))
            for index in inspector.get_indexes(table_name)
        }
        missing_idx = sorted(expected_index_signatures - actual_index_signatures, key=str)
        unexpected_idx = sorted(actual_index_signatures - expected_index_signatures, key=str)
        if missing_idx:
            missing_indexes[table_name] = [str(item) for item in missing_idx]
        if unexpected_idx:
            unexpected_indexes[table_name] = [str(item) for item in unexpected_idx]

        def fk_signature(foreign_key):
            return (
                tuple(foreign_key.get("constrained_columns") or ()),
                foreign_key.get("referred_table"),
                tuple(foreign_key.get("referred_columns") or ()),
            )

        expected_fks = {
            (
                tuple(foreign_key.parent.name for foreign_key in constraint.elements),
                constraint.elements[0].column.table.name,
                tuple(foreign_key.column.name for foreign_key in constraint.elements),
            )
            for constraint in metadata.tables[table_name].foreign_key_constraints
        }
        actual_fks = {
            fk_signature(foreign_key)
            for foreign_key in inspector.get_foreign_keys(table_name)
        }
        missing_fk = sorted(expected_fks - actual_fks, key=str)
        unexpected_fk = sorted(actual_fks - expected_fks, key=str)
        if missing_fk:
            missing_foreign_keys[table_name] = [str(item) for item in missing_fk]
        if unexpected_fk:
            unexpected_foreign_keys[table_name] = [str(item) for item in unexpected_fk]

        expected_pk = tuple(column.name for column in metadata.tables[table_name].primary_key.columns)
        actual_pk = tuple((inspector.get_pk_constraint(table_name).get("constrained_columns") or ()))
        if expected_pk != actual_pk:
            primary_key_differences[table_name] = {
                "expected": expected_pk, "actual": actual_pk
            }

        expected_unique = {
            (constraint.name, tuple(column.name for column in constraint.columns))
            for constraint in metadata.tables[table_name].constraints
            if constraint.__class__.__name__ == "UniqueConstraint"
        }
        actual_unique = {
            (constraint.get("name"), tuple(constraint.get("column_names") or ()))
            for constraint in inspector.get_unique_constraints(table_name)
        }
        if expected_unique != actual_unique:
            unique_constraint_differences[table_name] = {
                "expected": sorted(expected_unique, key=str),
                "actual": sorted(actual_unique, key=str),
            }

    return {
        "missing_tables": missing_tables,
        "unexpected_tables": unexpected_tables,
        "missing_columns": missing_columns,
        "unexpected_columns": unexpected_columns,
        "missing_indexes": missing_indexes,
        "unexpected_indexes": unexpected_indexes,
        "missing_foreign_keys": missing_foreign_keys,
        "unexpected_foreign_keys": unexpected_foreign_keys,
        "column_definition_differences": column_definition_differences,
        "primary_key_differences": primary_key_differences,
        "unique_constraint_differences": unique_constraint_differences,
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
