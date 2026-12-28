"""Private file storage adapter for local development and Supabase Storage.

Database rows store opaque object keys, never public URLs. The Supabase bucket
must be private; authorization is enforced by the API before files are read.
"""
import os
from pathlib import Path
from urllib.parse import quote

import requests


class StorageError(RuntimeError):
    """Raised when a configured file-storage backend cannot complete an operation."""


def _backend() -> str:
    value = os.getenv("STORAGE_BACKEND", "local").strip().lower()
    if value not in {"local", "supabase"}:
        raise StorageError("STORAGE_BACKEND must be 'local' or 'supabase'")
    return value


def _local_root() -> Path:
    configured = os.getenv("UPLOAD_ROOT")
    return Path(configured).expanduser().resolve() if configured else (
        Path(__file__).resolve().parents[2] / "uploads"
    ).resolve()


def _safe_key(key: str) -> str:
    normalized = str(key or "").replace("\\", "/").lstrip("/")
    parts = Path(normalized).parts
    if not normalized or not parts or any(part in {"", ".", ".."} for part in parts):
        raise StorageError("Invalid storage object key")
    return "/".join(parts)


def _supabase_config():
    base_url = os.getenv("SUPABASE_URL", "").rstrip("/")
    service_key = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")
    bucket = os.getenv("SUPABASE_STORAGE_BUCKET", "private-messages").strip()
    if not base_url or not service_key or not bucket:
        raise StorageError("Supabase Storage configuration is incomplete")
    return base_url, service_key, bucket


def store_file(key: str, data: bytes, content_type: str, *, upsert: bool = False) -> str:
    """Store bytes and return the private object key."""
    safe_key = _safe_key(key)
    if not isinstance(data, bytes) or not data:
        raise StorageError("Cannot store an empty file")

    if _backend() == "local":
        root = _local_root()
        target = (root / safe_key).resolve()
        if not target.is_relative_to(root):
            raise StorageError("Invalid storage object key")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        return safe_key

    base_url, service_key, bucket = _supabase_config()
    url = f"{base_url}/storage/v1/object/{quote(bucket, safe='')}/{quote(safe_key, safe='/')}"
    try:
        response = requests.post(
            url,
            headers={
                "Authorization": f"Bearer {service_key}",
                "apikey": service_key,
                "Content-Type": content_type or "application/octet-stream",
                "x-upsert": "true" if upsert else "false",
            },
            data=data,
            timeout=30,
        )
    except requests.RequestException as exc:
        raise StorageError("Supabase Storage upload request failed") from exc
    if response.status_code not in (200, 201):
        raise StorageError(f"Supabase Storage upload failed ({response.status_code})")
    return safe_key


def read_file(key: str) -> bytes:
    """Read bytes for an already-authorized private object."""
    safe_key = _safe_key(key)
    if _backend() == "local":
        root = _local_root()
        target = (root / safe_key).resolve()
        if not target.is_relative_to(root):
            raise StorageError("Invalid storage object key")
        if not target.is_file():
            raise FileNotFoundError(safe_key)
        return target.read_bytes()

    base_url, service_key, bucket = _supabase_config()
    url = f"{base_url}/storage/v1/object/{quote(bucket, safe='')}/{quote(safe_key, safe='/')}"
    try:
        response = requests.get(
            url,
            headers={"Authorization": f"Bearer {service_key}", "apikey": service_key},
            timeout=30,
        )
    except requests.RequestException as exc:
        raise StorageError("Supabase Storage download request failed") from exc
    if response.status_code == 404:
        raise FileNotFoundError(safe_key)
    if response.status_code != 200:
        raise StorageError(f"Supabase Storage download failed ({response.status_code})")
    return response.content


def delete_file(key: str) -> None:
    """Delete an object after a failed database transaction."""
    safe_key = _safe_key(key)
    if _backend() == "local":
        root = _local_root()
        target = (root / safe_key).resolve()
        if not target.is_relative_to(root):
            raise StorageError("Invalid storage object key")
        target.unlink(missing_ok=True)
        return

    base_url, service_key, bucket = _supabase_config()
    url = f"{base_url}/storage/v1/object/{quote(bucket, safe='')}/{quote(safe_key, safe='/')}"
    try:
        response = requests.delete(
            url,
            headers={"Authorization": f"Bearer {service_key}", "apikey": service_key},
            timeout=30,
        )
    except requests.RequestException as exc:
        raise StorageError("Supabase Storage delete request failed") from exc
    if response.status_code not in (200, 204, 404):
        raise StorageError(f"Supabase Storage delete failed ({response.status_code})")


def key_from_record_path(path: str) -> str:
    """Convert historical DB paths (uploads/images/...) to private object keys."""
    normalized = str(path or "").replace("\\", "/")
    if normalized.startswith("uploads/"):
        normalized = normalized[len("uploads/"):]
    return _safe_key(normalized)
