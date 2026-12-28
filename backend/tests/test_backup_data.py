import sqlite3

import pytest

from scripts.backup_data import create_backup, sqlite_database_path, verify_media_backup, verify_sqlite_backup


def test_sqlite_database_path_resolves_relative_database(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert sqlite_database_path("sqlite:///./college.db") == tmp_path / "college.db"


def test_backup_creates_consistent_database_copy_and_media_archive(tmp_path):
    database = tmp_path / "college.db"
    with sqlite3.connect(database) as connection:
        connection.execute("CREATE TABLE sample (id INTEGER PRIMARY KEY, value TEXT)")
        connection.execute("INSERT INTO sample(value) VALUES ('preserved')")

    uploads = tmp_path / "uploads"
    uploads.mkdir()
    (uploads / "sample.txt").write_text("media", encoding="utf-8")
    output = tmp_path / "backups"

    db_backup, media_backup = create_backup(
        output, f"sqlite:///{database.as_posix()}", uploads
    )

    with sqlite3.connect(db_backup) as connection:
        assert connection.execute("SELECT value FROM sample").fetchone()[0] == "preserved"
    assert media_backup is not None and media_backup.is_file()


def test_backup_rejects_non_sqlite_database():
    with pytest.raises(ValueError):
        sqlite_database_path("postgresql://user:pass@localhost/db")


def test_backup_integrity_verifiers_accept_valid_artifacts(tmp_path):
    database = tmp_path / "valid.sqlite3"
    with sqlite3.connect(database) as connection:
        connection.execute("CREATE TABLE item (id INTEGER PRIMARY KEY)")
    verify_sqlite_backup(database)

    import tarfile
    archive_path = tmp_path / "media.tar.gz"
    sample = tmp_path / "sample.txt"
    sample.write_text("ok", encoding="utf-8")
    with tarfile.open(archive_path, "w:gz") as archive:
        archive.add(sample, arcname="uploads/sample.txt")
    verify_media_backup(archive_path)


def test_media_backup_verifier_rejects_path_traversal(tmp_path):
    import io
    import tarfile

    archive_path = tmp_path / "unsafe.tar.gz"
    with tarfile.open(archive_path, "w:gz") as archive:
        info = tarfile.TarInfo("../outside.txt")
        info.size = 1
        archive.addfile(info, io.BytesIO(b"x"))
    with pytest.raises(RuntimeError):
        verify_media_backup(archive_path)
