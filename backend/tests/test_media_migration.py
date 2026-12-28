from pathlib import Path

from scripts import migrate_local_media_to_supabase as migration


class FakeDB:
    def close(self):
        pass


def test_media_migration_dry_run_does_not_upload_or_delete(tmp_path, monkeypatch, capsys):
    (tmp_path / "images").mkdir()
    source = tmp_path / "images" / "photo.png"
    source.write_bytes(b"image-bytes")
    monkeypatch.setattr(migration.file_storage, "_local_root", lambda: tmp_path)
    monkeypatch.setattr(
        migration,
        "collect_media",
        lambda _db: iter([("ImageMessage", 7, "images/photo.png")]),
    )

    def unexpected_upload(*_args, **_kwargs):
        raise AssertionError("dry-run must not upload")

    monkeypatch.setattr(migration.file_storage, "store_file", unexpected_upload)
    result = migration.copy_media_records(FakeDB(), apply=False)

    assert result == {"total": 1, "copied": 0, "missing": [], "failures": []}
    assert source.read_bytes() == b"image-bytes"
    assert "Would copy ImageMessage id=7" in capsys.readouterr().out


def test_media_migration_apply_copies_bytes_and_keeps_local_source(tmp_path, monkeypatch):
    (tmp_path / "voice_messages").mkdir()
    source = tmp_path / "voice_messages" / "voice.webm"
    source.write_bytes(b"audio-bytes")
    monkeypatch.setattr(migration.file_storage, "_local_root", lambda: tmp_path)
    monkeypatch.setattr(
        migration,
        "collect_media",
        lambda _db: iter([("VoiceMessage", 9, "voice_messages/voice.webm")]),
    )
    uploads = []
    monkeypatch.setattr(
        migration.file_storage,
        "store_file",
        lambda key, data, content_type, **kwargs: uploads.append((key, data, content_type, kwargs)),
    )

    result = migration.copy_media_records(FakeDB(), apply=True)

    assert result == {"total": 1, "copied": 1, "missing": [], "failures": []}
    assert uploads == [(
        "voice_messages/voice.webm",
        b"audio-bytes",
        "video/webm",
        {"upsert": True},
    )]
    assert source.read_bytes() == b"audio-bytes"


def test_media_migration_reports_missing_local_file(tmp_path, monkeypatch):
    monkeypatch.setattr(migration.file_storage, "_local_root", lambda: tmp_path)
    monkeypatch.setattr(
        migration,
        "collect_media",
        lambda _db: iter([("ImageMessage", 10, "images/missing.png")]),
    )
    result = migration.copy_media_records(FakeDB(), apply=True)

    assert result["copied"] == 0
    assert result["missing"] == ["ImageMessage id=10: local file missing"]
    assert result["failures"] == []


def test_media_migration_reports_upload_failure_without_deleting_source(tmp_path, monkeypatch):
    (tmp_path / "images").mkdir()
    source = tmp_path / "images" / "photo.png"
    source.write_bytes(b"image-bytes")
    monkeypatch.setattr(migration.file_storage, "_local_root", lambda: tmp_path)
    monkeypatch.setattr(
        migration,
        "collect_media",
        lambda _db: iter([("ImageMessage", 11, "images/photo.png")]),
    )

    def fail_upload(*_args, **_kwargs):
        raise migration.file_storage.StorageError("simulated upload failure")

    monkeypatch.setattr(migration.file_storage, "store_file", fail_upload)
    result = migration.copy_media_records(FakeDB(), apply=True)

    assert result["copied"] == 0
    assert result["failures"] == ["ImageMessage id=11: StorageError"]
    assert source.read_bytes() == b"image-bytes"
