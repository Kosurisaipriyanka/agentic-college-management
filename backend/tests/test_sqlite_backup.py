import sqlite3

import pytest

from scripts.backup_sqlite_database import backup_sqlite_database


def test_sqlite_backup_copies_database_and_passes_integrity_check(tmp_path):
    source = tmp_path / "college.db"
    destination = tmp_path / "backups" / "college-backup.db"
    with sqlite3.connect(source) as connection:
        connection.execute("CREATE TABLE students (id INTEGER PRIMARY KEY, registration TEXT)")
        connection.execute("INSERT INTO students (registration) VALUES ('REG001')")

    result = backup_sqlite_database(str(source), str(destination))

    assert result["integrity"] == "ok"
    assert result["size_bytes"] > 0
    with sqlite3.connect(destination) as connection:
        assert connection.execute("SELECT registration FROM students").fetchone() == ("REG001",)


def test_sqlite_backup_never_overwrites_existing_destination(tmp_path):
    source = tmp_path / "college.db"
    destination = tmp_path / "backup.db"
    source.touch()
    destination.write_bytes(b"keep-existing-backup")

    with pytest.raises(FileExistsError):
        backup_sqlite_database(str(source), str(destination))
    assert destination.read_bytes() == b"keep-existing-backup"


def test_sqlite_backup_rejects_same_source_and_destination(tmp_path):
    source = tmp_path / "college.db"
    source.touch()
    with pytest.raises(ValueError, match="must differ"):
        backup_sqlite_database(str(source), str(source))


def test_sqlite_backup_rejects_missing_source(tmp_path):
    with pytest.raises(FileNotFoundError):
        backup_sqlite_database(str(tmp_path / "missing.db"), str(tmp_path / "backup.db"))
