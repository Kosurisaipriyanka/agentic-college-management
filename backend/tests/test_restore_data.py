import sqlite3
import tarfile

import pytest

from scripts.restore_data import restore_database, restore_media


def test_restore_database_creates_new_database_without_changing_backup(tmp_path):
    backup = tmp_path / "backup.sqlite3"
    with sqlite3.connect(backup) as connection:
        connection.execute("CREATE TABLE sample (value TEXT)")
        connection.execute("INSERT INTO sample VALUES ('safe')")
    target = tmp_path / "restore" / "college.db"
    restored = restore_database(backup, target)
    with sqlite3.connect(restored) as connection:
        assert connection.execute("SELECT value FROM sample").fetchone()[0] == "safe"
    with sqlite3.connect(backup) as connection:
        assert connection.execute("SELECT value FROM sample").fetchone()[0] == "safe"


def test_restore_database_refuses_to_overwrite_existing_target(tmp_path):
    backup = tmp_path / "backup.sqlite3"
    with sqlite3.connect(backup) as connection:
        connection.execute("CREATE TABLE sample (value TEXT)")
    target = tmp_path / "existing.db"
    target.write_text("keep", encoding="utf-8")
    with pytest.raises(FileExistsError):
        restore_database(backup, target)
    assert target.read_text(encoding="utf-8") == "keep"


def test_restore_media_extracts_to_new_directory(tmp_path):
    source = tmp_path / "uploads"
    source.mkdir()
    (source / "photo.txt").write_text("media", encoding="utf-8")
    archive_path = tmp_path / "media.tar.gz"
    with tarfile.open(archive_path, "w:gz") as archive:
        archive.add(source, arcname="uploads")
    target = tmp_path / "restore" / "uploads"
    restore_media(archive_path, target)
    assert (target / "photo.txt").read_text(encoding="utf-8") == "media"


def test_restore_media_refuses_non_empty_destination(tmp_path):
    source = tmp_path / "uploads"
    source.mkdir()
    (source / "photo.txt").write_text("media", encoding="utf-8")
    archive_path = tmp_path / "media.tar.gz"
    with tarfile.open(archive_path, "w:gz") as archive:
        archive.add(source, arcname="uploads")
    target = tmp_path / "existing"
    target.mkdir()
    (target / "keep.txt").write_text("keep", encoding="utf-8")
    with pytest.raises(FileExistsError):
        restore_media(archive_path, target)
    assert (target / "keep.txt").read_text(encoding="utf-8") == "keep"


def test_restore_database_does_not_replace_existing_target(tmp_path):
    backup = tmp_path / "backup.sqlite3"
    with sqlite3.connect(backup) as connection:
        connection.execute("CREATE TABLE sample (value TEXT)")
    target = tmp_path / "target.sqlite3"
    target.write_text("existing", encoding="utf-8")
    with pytest.raises(FileExistsError):
        restore_database(backup, target)
    assert target.read_text(encoding="utf-8") == "existing"
