import pytest

from app.services import file_storage


def test_local_storage_round_trip_and_delete(tmp_path, monkeypatch):
    monkeypatch.setenv("STORAGE_BACKEND", "local")
    monkeypatch.setenv("UPLOAD_ROOT", str(tmp_path))

    key = file_storage.store_file("images/test.png", b"png-data", "image/png")
    assert key == "images/test.png"
    assert file_storage.read_file(key) == b"png-data"

    file_storage.delete_file(key)
    with pytest.raises(FileNotFoundError):
        file_storage.read_file(key)


@pytest.mark.parametrize("key", ["../secret.txt", "images/../../secret.txt", ""])
def test_storage_rejects_traversal_and_empty_keys(key):
    with pytest.raises(file_storage.StorageError):
        file_storage._safe_key(key)


def test_storage_rejects_empty_payload():
    with pytest.raises(file_storage.StorageError):
        file_storage.store_file("images/empty.png", b"", "image/png")


def test_supabase_storage_upload_download_and_delete(monkeypatch):
    monkeypatch.setenv("STORAGE_BACKEND", "supabase")
    monkeypatch.setenv("SUPABASE_URL", "https://project.supabase.co")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "test-service-role-key")
    monkeypatch.setenv("SUPABASE_STORAGE_BUCKET", "private-messages")

    class Response:
        def __init__(self, status_code, content=b""):
            self.status_code = status_code
            self.content = content

    calls = []

    def fake_request(method, url, **kwargs):
        calls.append((method, url, kwargs))
        if method == "GET":
            return Response(200, b"private-data")
        return Response(200)

    monkeypatch.setattr(file_storage.requests, "post", lambda url, **kw: fake_request("POST", url, **kw))
    monkeypatch.setattr(file_storage.requests, "get", lambda url, **kw: fake_request("GET", url, **kw))
    monkeypatch.setattr(file_storage.requests, "delete", lambda url, **kw: fake_request("DELETE", url, **kw))

    key = file_storage.store_file("voice_messages/sample.webm", b"audio", "audio/webm")
    assert key == "voice_messages/sample.webm"
    assert file_storage.read_file(key) == b"private-data"
    file_storage.delete_file(key)

    assert [call[0] for call in calls] == ["POST", "GET", "DELETE"]
    assert all("private-messages" in call[1] for call in calls)
    assert all(call[2]["headers"]["Authorization"] == "Bearer test-service-role-key" for call in calls)


def test_supabase_missing_object_returns_file_not_found(monkeypatch):
    monkeypatch.setenv("STORAGE_BACKEND", "supabase")
    monkeypatch.setenv("SUPABASE_URL", "https://project.supabase.co")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "test-service-role-key")
    monkeypatch.setattr(file_storage.requests, "get", lambda *_args, **_kwargs: type("R", (), {"status_code": 404})())

    with pytest.raises(FileNotFoundError):
        file_storage.read_file("images/missing.png")


def test_legacy_database_upload_paths_map_to_private_object_keys():
    assert file_storage.key_from_record_path("uploads/images/abc.png") == "images/abc.png"
    assert file_storage.key_from_record_path("uploads/voice_messages/abc.webm") == "voice_messages/abc.webm"


def test_legacy_path_traversal_is_rejected():
    with pytest.raises(file_storage.StorageError):
        file_storage.key_from_record_path("uploads/images/../../secret.txt")


def test_dot_only_key_is_rejected():
    with pytest.raises(file_storage.StorageError):
        file_storage._safe_key(".")


def test_windows_style_legacy_path_maps_to_private_object_key():
    assert file_storage.key_from_record_path(r"uploads\\images\\abc.png") == "images/abc.png"


def test_supabase_network_errors_are_reported_as_storage_errors(monkeypatch):
    monkeypatch.setenv("STORAGE_BACKEND", "supabase")
    monkeypatch.setenv("SUPABASE_URL", "https://project.supabase.co")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "test-service-role-key")

    def fail_request(*_args, **_kwargs):
        raise file_storage.requests.Timeout("timed out")

    monkeypatch.setattr(file_storage.requests, "post", fail_request)
    with pytest.raises(file_storage.StorageError, match="upload request failed"):
        file_storage.store_file("images/a.png", b"image", "image/png")

    monkeypatch.setattr(file_storage.requests, "get", fail_request)
    with pytest.raises(file_storage.StorageError, match="download request failed"):
        file_storage.read_file("images/a.png")

    monkeypatch.setattr(file_storage.requests, "delete", fail_request)
    with pytest.raises(file_storage.StorageError, match="delete request failed"):
        file_storage.delete_file("images/a.png")


def test_supabase_upload_can_enable_upsert_for_migration(monkeypatch):
    monkeypatch.setenv("STORAGE_BACKEND", "supabase")
    monkeypatch.setenv("SUPABASE_URL", "https://project.supabase.co")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "test-service-role-key")
    captured = {}

    class Response:
        status_code = 200

    def fake_post(_url, **kwargs):
        captured.update(kwargs)
        return Response()

    monkeypatch.setattr(file_storage.requests, "post", fake_post)
    file_storage.store_file("images/old.png", b"image", "image/png", upsert=True)
    assert captured["headers"]["x-upsert"] == "true"
