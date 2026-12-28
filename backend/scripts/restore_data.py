"""Restore verified SQLite and uploaded-media backups into NEW destinations only.

This utility never overwrites an existing database or non-empty uploads directory.
Run from backend/ after reviewing the target paths:
python scripts/restore_data.py --database-backup ./backups/college-....sqlite3 --target-db ./restore-test/college.db --media-archive ./backups/uploads-....tar.gz --target-uploads ./restore-test/uploads --confirm
"""
import argparse
import os
from pathlib import Path
import shutil
import sqlite3
import tarfile
import tempfile

from scripts.backup_data import verify_media_backup, verify_sqlite_backup


def restore_database(backup_path: Path, target_path: Path) -> Path:
    backup_path = backup_path.resolve()
    target_path = target_path.resolve()
    if not backup_path.is_file():
        raise FileNotFoundError(f"Database backup not found: {backup_path}")
    verify_sqlite_backup(backup_path)
    if target_path == backup_path:
        raise ValueError("Restore target must be different from the backup file.")
    if target_path.exists():
        raise FileExistsError(f"Refusing to overwrite existing database: {target_path}")
    target_path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix="restore-", suffix=".sqlite3", dir=target_path.parent)
    os.close(fd)
    temp_path = Path(temp_name)
    try:
        with sqlite3.connect(str(backup_path)) as source:
            with sqlite3.connect(str(temp_path)) as target:
                source.backup(target)
        verify_sqlite_backup(temp_path)
        # Atomic no-clobber install: unlike os.replace(), os.link() fails if a
        # target appeared after the earlier existence check.
        os.link(temp_path, target_path)
        temp_path.unlink()
    finally:
        if temp_path.exists():
            temp_path.unlink()
    return target_path


def restore_media(archive_path: Path, target_dir: Path) -> Path:
    archive_path = archive_path.resolve()
    target_dir = target_dir.resolve()
    if not archive_path.is_file():
        raise FileNotFoundError(f"Media archive not found: {archive_path}")
    verify_media_backup(archive_path)
    if target_dir.exists() and any(target_dir.iterdir()):
        raise FileExistsError(f"Refusing to restore into non-empty directory: {target_dir}")
    target_dir.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix="media-restore-", dir=target_dir.parent))
    try:
        with tarfile.open(archive_path, "r:gz") as archive:
            for member in archive.getmembers():
                relative = Path(member.name)
                if relative.is_absolute() or ".." in relative.parts:
                    raise RuntimeError("Unsafe path in media archive")
                if not (member.isfile() or member.isdir()):
                    raise RuntimeError("Media archive contains unsupported link or special-file entries")
            archive.extractall(staging, filter="data")
        extracted = staging / "uploads"
        if not extracted.is_dir():
            raise RuntimeError("Media archive does not contain the expected uploads directory")
        if target_dir.exists():
            target_dir.rmdir()
        os.replace(extracted, target_dir)
    finally:
        shutil.rmtree(staging, ignore_errors=True)
    return target_dir


def main():
    parser = argparse.ArgumentParser(description="Restore backups to new, empty destinations.")
    parser.add_argument("--database-backup", type=Path, required=True)
    parser.add_argument("--target-db", type=Path, required=True)
    parser.add_argument("--media-archive", type=Path)
    parser.add_argument("--target-uploads", type=Path)
    parser.add_argument("--confirm", action="store_true", help="Confirm that target paths were reviewed.")
    args = parser.parse_args()
    if not args.confirm:
        parser.error("Review target paths and pass --confirm to proceed.")
    if bool(args.media_archive) != bool(args.target_uploads):
        parser.error("--media-archive and --target-uploads must be supplied together.")
    print(f"Restored database: {restore_database(args.database_backup, args.target_db)}")
    if args.media_archive:
        print(f"Restored media: {restore_media(args.media_archive, args.target_uploads)}")


if __name__ == "__main__":
    main()
