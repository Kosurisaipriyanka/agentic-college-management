"""Copy existing local message attachments to private Supabase Storage.

Run from backend/:
    python scripts/migrate_local_media_to_supabase.py          # dry run
    python scripts/migrate_local_media_to_supabase.py --apply  # copy files

The script never deletes local files or changes database rows.
"""
import argparse
import mimetypes
import os
import sys
from pathlib import Path

from app.database import SessionLocal
from app.models.image_message import ImageMessage
from app.models.voice_message import VoiceMessage
from app.services import file_storage


def collect_media(db):
    for model, column_name in (
        (ImageMessage, "image_path"),
        (VoiceMessage, "audio_path"),
    ):
        for record in db.query(model).all():
            stored_path = getattr(record, column_name)
            key = file_storage.key_from_record_path(stored_path)
            yield model.__name__, record.id, key


def copy_media_records(db, *, apply: bool = False):
    """Copy every available local attachment; retain source files for rollback."""
    local_root = file_storage._local_root()
    copied = 0
    missing = []
    failures = []
    media_items = list(collect_media(db))

    for model_name, record_id, key in media_items:
        source = (local_root / key).resolve()
        if not source.is_relative_to(local_root) or not source.is_file():
            missing.append(f"{model_name} id={record_id}: local file missing")
            continue

        if not apply:
            print(f"Would copy {model_name} id={record_id} -> {key}")
            continue

        try:
            data = source.read_bytes()
            content_type = mimetypes.guess_type(source.name)[0] or "application/octet-stream"
            file_storage.store_file(key, data, content_type, upsert=True)
            copied += 1
        except Exception as exc:
            failures.append(f"{model_name} id={record_id}: {type(exc).__name__}")
            print(f"FAILED {model_name} id={record_id}")
        else:
            print(f"Copied {model_name} id={record_id}")

    return {"total": len(media_items), "copied": copied, "missing": missing, "failures": failures}


def main():
    parser = argparse.ArgumentParser(description="Copy local image and voice attachments to Supabase Storage.")
    parser.add_argument("--apply", action="store_true", help="Perform uploads. Without this flag, only preview.")
    args = parser.parse_args()

    if os.getenv("STORAGE_BACKEND", "").strip().lower() != "supabase":
        parser.error("Set STORAGE_BACKEND=supabase in backend/.env before running this migration.")

    # Fail early if the private storage credentials are incomplete.
    file_storage._supabase_config()
    db = SessionLocal()
    try:
        print("Mode:", "UPLOAD" if args.apply else "DRY RUN")
        summary = copy_media_records(db, apply=args.apply)
        print(f"Found {summary['total']} attachment records.")
        print(f"Copied: {summary['copied']}")
        print(f"Missing local files: {len(summary['missing'])}")
        print(f"Upload failures: {len(summary['failures'])}")
        for issue in summary["missing"] + summary["failures"]:
            print(" -", issue)

        if summary["missing"] or summary["failures"]:
            return 1
        if not args.apply:
            print("Dry run only. Add --apply after taking and verifying a backup.")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
