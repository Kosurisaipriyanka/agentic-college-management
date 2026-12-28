"""Create consistent SQLite and uploaded-media backups for a single-instance deployment.

Run from backend/: python scripts/backup_data.py --output-dir ./backups
This utility intentionally supports SQLite only. Use your managed database provider's
backup/export tooling for PostgreSQL or other database engines.
"""
import argparse
from datetime import datetime, timezone
import os
from pathlib import Path
import sqlite3
import tarfile

from sqlalchemy.engine import make_url


def sqlite_database_path(database_url: str) -> Path:
    url = make_url(database_url)
    if not url.drivername.startswith("sqlite"):
        raise ValueError("This backup script supports SQLite only; use the managed database backup tool.")
    if url.database in (None, "", ":memory:"):
        raise ValueError("A file-backed SQLite DATABASE_URL is required.")
    path = Path(url.database)
    return path if path.is_absolute() else Path.cwd() / path


def create_backup(output_dir: Path, database_url: str, uploads_dir: Path) -> tuple[Path, Path | None]:
    source = sqlite_database_path(database_url)
    if not source.is_file():
        raise FileNotFoundError(f"SQLite database not found: {source}")
    output_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    database_backup = output_dir / f"college-{stamp}.sqlite3"

    # sqlite3 backup API safely copies a live database, unlike a raw file copy.
    with sqlite3.connect(str(source)) as source_connection:
        with sqlite3.connect(str(database_backup)) as backup_connection:
            source_connection.backup(backup_connection)

    verify_sqlite_backup(database_backup)

    media_backup = None
    if uploads_dir.exists() and any(uploads_dir.iterdir()):
        media_backup = output_dir / f"uploads-{stamp}.tar.gz"
        with tarfile.open(media_backup, "w:gz") as archive:
            archive.add(uploads_dir, arcname="uploads")

    if media_backup is not None:
        verify_media_backup(media_backup)
    return database_backup, media_backup


def verify_sqlite_backup(backup_path: Path) -> None:
    with sqlite3.connect(str(backup_path)) as connection:
        result = connection.execute("PRAGMA integrity_check").fetchone()
    if not result or result[0] != "ok":
        raise RuntimeError(f"SQLite backup integrity check failed: {result}")


def verify_media_backup(backup_path: Path) -> None:
    with tarfile.open(backup_path, "r:gz") as archive:
        members = archive.getmembers()
        if not members:
            raise RuntimeError("Uploaded-media backup archive is empty")
        for member in members:
            member_path = Path(member.name)
            if member_path.is_absolute() or ".." in member_path.parts:
                raise RuntimeError("Uploaded-media backup contains an unsafe archive path")


def main():
    parser = argparse.ArgumentParser(description="Back up the SQLite database and uploaded media.")
    parser.add_argument("--output-dir", type=Path, default=Path("backups"))
    parser.add_argument("--uploads-dir", type=Path, default=Path("uploads"))
    args = parser.parse_args()

    database_url = os.getenv("DATABASE_URL", "sqlite:///./college.db")
    database_backup, media_backup = create_backup(args.output_dir, database_url, args.uploads_dir)
    print(f"Database backup: {database_backup}")
    print(f"Media backup: {media_backup if media_backup else 'No uploaded media found'}")


if __name__ == "__main__":
    main()
