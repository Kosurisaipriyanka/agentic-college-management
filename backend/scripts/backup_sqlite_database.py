"""Create and verify a non-overwriting SQLite backup before schema changes.

Run from backend/:
    python scripts/backup_sqlite_database.py college.db backups/college-before-migration.db
"""
import argparse
import sqlite3
from pathlib import Path


def backup_sqlite_database(source_path: str, destination_path: str) -> dict:
    source = Path(source_path).expanduser().resolve()
    destination = Path(destination_path).expanduser().resolve()

    if not source.is_file():
        raise FileNotFoundError(f"SQLite source database does not exist: {source}")
    if source == destination:
        raise ValueError("Backup destination must differ from source database")
    if destination.exists():
        raise FileExistsError(f"Refusing to overwrite existing backup: {destination}")

    destination.parent.mkdir(parents=True, exist_ok=True)
    try:
        with sqlite3.connect(f"file:{source.as_posix()}?mode=ro", uri=True) as source_db:
            integrity = source_db.execute("PRAGMA integrity_check").fetchone()[0]
            if integrity != "ok":
                raise RuntimeError(f"Source SQLite integrity check failed: {integrity}")
            with sqlite3.connect(destination) as backup_db:
                source_db.backup(backup_db)
                backup_integrity = backup_db.execute("PRAGMA integrity_check").fetchone()[0]
                if backup_integrity != "ok":
                    raise RuntimeError(f"Backup SQLite integrity check failed: {backup_integrity}")
    except Exception:
        destination.unlink(missing_ok=True)
        raise

    return {"source": str(source), "backup": str(destination), "integrity": "ok", "size_bytes": destination.stat().st_size}


def main():
    parser = argparse.ArgumentParser(description="Create and verify a SQLite database backup.")
    parser.add_argument("source", help="Path to the existing SQLite database")
    parser.add_argument("destination", help="New backup path; existing files are never overwritten")
    args = parser.parse_args()
    result = backup_sqlite_database(args.source, args.destination)
    print("SQLite backup completed and verified.")
    print(result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
