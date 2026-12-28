# Agentic College Management System

FastAPI backend for student, parent, counsellor and HOD attendance and academic-record workflows.

## Included
- JWT-based login and role checks
- Attendance dashboards and CSV/XLSX attendance sync
- Parent/counsellor text and voice messaging, counselling notes, and secure HOD/counsellor-to-parent image messages
- HOD attendance risk summaries, import history, and counsellor assignment management
- Degree-credit progress with explicit pending verification and HOD updates (Regular 165 / Honors 190 per the current master specification)
- Academic profile, course catalogue, student registrations, assessment marks, backlog/detention history, and permanent academic-category history models
- Role-scoped read-only academic record API for students, parents, assigned counsellors, and HOD
- Parent-child link table and linked-child listing endpoint; legacy single-child mapping remains supported
- Human-in-the-loop attendance agent: verified database facts, deterministic risk rules, conditional lightweight local Ollama wording, and staff review

## Attendance import file format
The HOD attendance upload requires these columns: `student_uni_id`, `coursecode`, and `attendance_percentage`. To calculate weighted overall attendance correctly, include at least one complete matching class-count pair from the ERP export: `l_actual_conducted` with `l_attended`, `t_actual_conducted` with `t_attended`, `p_actual_conducted` with `p_attended`, or `s_actual_conducted` with `s_attended`. If a count column is present, its matching column must also be present. Upload one course file at a time and review skipped-row errors.

## Academic module implementation status
The academic data layer and read-only record API are an initial foundation. Full academic-data imports, curriculum and course management, marks entry/review workflows, HOD change approvals, reports, and complete role-specific screens remain in progress. No illustrative marks, grades, CGPA, registrations, or backlog values are generated.

Faculty-management details and faculty-course mapping are not included in the current scope.

## Run locally (Windows PowerShell)
1. Install Python 3.11 or newer.
2. Open PowerShell in `backend`.
3. Run:
   ```powershell
   python -m venv venv
   .\\venv\\Scripts\\Activate.ps1
   pip install -r requirements.txt
   ```
4. Copy `.env.example` to `.env` and replace `JWT_SECRET_KEY` with a strong random secret. Never commit `.env`.
5. Start the API:
   ```powershell
   uvicorn app.main:app --reload
   ```
6. Open http://127.0.0.1:8000/docs

## First-time HOD account setup
Because legacy plaintext passwords are rejected, bootstrap the verified HOD account once before logging into the app. From the `backend` folder in PowerShell, set the actual employee ID from the staff workbook and a new strong password in your terminal (do not put these values in source files):

```powershell
$env:HOD_USER_ID="REPLACE_WITH_VERIFIED_4_DIGIT_EMPLOYEE_ID"
$env:HOD_NAME="Dr. P Satyanarayana"
$env:HOD_PASSWORD="REPLACE_WITH_A_STRONG_PASSWORD_12_CHARS_OR_MORE"
python scripts/bootstrap_hod.py
```

After the script succeeds, use that ID and password to sign in. The script refuses to convert an existing non-HOD account into a HOD account.

## Optional voice transcription
Whisper is optional so the API can start without downloading the large speech model dependencies. To enable automatic English/Telugu voice transcription, install the main requirements first, then run `pip install -r requirements-voice.txt` from the `backend` directory. The first transcription may download the Whisper model and can be slow on CPU. If the optional package is missing, the API returns HTTP 503 with setup guidance; voice recording and playback remain separate features.

## Optional local LLM
The attendance agent uses a small local model by default: `qwen2.5:1.5b`. Install Ollama, then run `ollama pull qwen2.5:1.5b` once. The LLM is called only when overall or subject attendance is below 85%; for healthy attendance, a simple template is used instead. The model only rewrites the wording—it never calculates attendance, invents student facts, or sends messages. Generation is limited to 128 tokens with low temperature, and the request times out after 12 seconds. If Ollama is unavailable, the system falls back to a deterministic template. Staff must review and approve every draft before it is sent.

## Agent endpoints
- `GET /agent/attendance/{student_registration_number}`: attendance summary.
- `POST /agent/attendance/{student_registration_number}/draft-parent-message`: saves an auditable draft; it does not send automatically.
- `GET /agent/drafts/pending`: HOD/counsellor lists drafts they are authorized to review.
- `POST /agent/drafts/{draft_id}/approve`: authorized reviewer approves and sends the exact saved draft to the linked parent.
- `POST /agent/drafts/{draft_id}/reject`: records rejection without sending.
- `POST /hod/import-students`: HOD imports the IoT student roster (CSV/XLSX: `student_uni_id`, `name`, `year`). Imported accounts are locked until provisioned.
- `POST /hod/import-subjects`: HOD imports verified course names (CSV/XLSX: `coursecode`, `course_name`, `year`).
- `POST /hod/provision-account`: HOD securely creates/resets a student, parent, or counsellor account using verified IDs; passwords must be at least 12 characters and are stored as bcrypt hashes.
- `POST /hod/assign-counsellor`: HOD assigns a student to a counsellor using their existing account ID.
- `GET /credits/{student_registration_number}`: authorized dashboard credit progress.
- `PUT /credits/{student_registration_number}`: HOD updates verified program type and completed-credit total.
- `POST /messages/send-image`: HOD or assigned counsellor sends an image to the parent linked to an IoT student.
- `GET /messages/image/{image_message_id}`: authenticated sender or receiver retrieves an image.
- `GET /messages/images/received`: parent sees received images; HOD/counsellor see images they sent.
- Voice endpoints under `/voice-messages` support upload, inbox, authenticated playback, Telugu/English transcription, and transcript review.

### Database and uploaded-media backups
The backup utility copies a live SQLite database using SQLite's online backup API and separately archives uploaded files.

From the `backend` directory:
```powershell
python scripts/backup_data.py --output-dir ./backups --uploads-dir ./uploads
```

For the Docker Compose deployment, run inside the API container so the configured `DATABASE_URL` and persistent media volume are used:
```powershell
docker compose exec api python scripts/backup_data.py --output-dir /data/backups --uploads-dir /app/uploads
```
The database backup is written under the persistent `college_data` volume and the media archive is written alongside it. Copy backups off the deployment host regularly and encrypt them because they contain private student records and messages. Periodically test restoring both the SQLite file and media archive. This script supports SQLite only; use the database provider's managed backup/export tooling for PostgreSQL.

### Safe restore test
Restore scripts never overwrite an existing database or a non-empty uploads directory. First create backups, then choose a separate empty test destination.

From the `backend` directory:
```powershell
python scripts/restore_data.py --database-backup .\backups\college-YYYYMMDD.sqlite3 --target-db .\restore-test\college.db --media-archive .\backups\uploads-YYYYMMDD.tar.gz --target-uploads .\restore-test\uploads --confirm
```
Replace the example backup filenames with the actual filenames printed by `backup_data.py`. If no media archive was created, omit both `--media-archive` and `--target-uploads`.

After restoration, inspect the restored database using a separate temporary `DATABASE_URL`, verify representative student records and uploaded files, and only then consider a controlled recovery. Never point the live application at a restore-test directory. Keep encrypted off-host backups and follow the institution's data-retention and privacy requirements.

### Read-only schema audit before generating migrations
Before creating the initial Alembic revision, run this from the `backend` directory against a copy of the current database first:
```powershell
python scripts/audit_database_schema.py
```
The script compares ORM table and column names, column types and nullability, indexes, primary keys, unique constraints, and foreign-key relationships with the selected database. It is read-only: it does not create, alter, or delete database objects. It does not compare server defaults or check constraints, and dialects may represent types and indexes differently; review the database-specific output before baselining or applying a migration. Review those details separately before baselining an existing database or applying a migration.

Do not generate a production migration from an empty or guessed database. Use the real schema from a backed-up database copy, inspect the generated revision, test upgrade and downgrade on disposable copies, and only then plan production rollout.

### Versioned database migration setup
Alembic configuration is now included under `backend/alembic.ini` and `backend/migrations/`. The environment loads the application's SQLAlchemy metadata, including the registered ORM models, and reads `DATABASE_URL`.

From the `backend` directory after installing requirements:
```powershell
alembic revision --autogenerate -m "initial schema"
```
Review the generated migration carefully before applying it. In particular:
- Compare every generated table, column, index, foreign key and constraint with the real database and source workbook requirements.
- For an existing database already created by the application, do not blindly run the initial migration; first compare the actual schema and use `alembic stamp` only after confirming that the database exactly matches that revision.
- Back up the database before any migration. Test both upgrade and restore on a copy of the database.
- Apply approved migrations explicitly with `alembic upgrade head` before deploying the matching application version.
- Never generate and apply migrations automatically on production startup.

- Set `AUTO_CREATE_TABLES=false` in production so application startup does not silently create schema objects. Local development defaults to `true` for compatibility. Apply reviewed Alembic revisions explicitly before starting a release that needs schema changes. Invalid values cause startup to fail.

When `AUTO_CREATE_TABLES=true`, the application calls `Base.metadata.create_all()` at startup for local-development compatibility. With `AUTO_CREATE_TABLES=false`, it skips this operation. This is not a substitute for Alembic and does not alter existing tables. The repository does not yet contain a reviewed initial schema revision, so production database migration readiness is **not complete**.

## Deployment and database safety
- The API refuses to start if `JWT_SECRET_KEY` is missing, shorter than 32 characters, or still resembles a placeholder. Generate a unique value with `python -c "import secrets; print(secrets.token_urlsafe(48))"`.
- Keep production secrets in the deployment platform's secret/environment settings. Never put real secrets in GitHub, Docker images, or committed `.env` files.
- The Docker image runs the API as an unprivileged `appuser`; the Compose SQLite database and uploads use persistent named volumes.
- `Base.metadata.create_all()` creates missing tables but does not safely alter existing tables or migrate data. It is not a migration system. Back up the database before model changes; production schema changes need reviewed, versioned migrations before rollout.
- For production, use a managed database with automated backups where possible. If SQLite is retained for a small single-instance deployment, keep its persistent volume and schedule tested backups; do not run multiple API replicas against one SQLite file.
- Restrict API access with HTTPS and configure `CORS_ALLOWED_ORIGINS` as a comma-separated list of exact trusted browser frontend origins. Do not use `*` with credentials. Native Flutter mobile clients do not require browser CORS.
- Image and voice uploads are stored under `backend/uploads/`, mounted to the persistent Docker volume `uploaded_files` at `/app/uploads`. The Compose database is stored in `college_data` at `/data/college.db`. Back up both volumes; database backups alone do not preserve uploaded media.
- Limit upload sizes and file types, and test full restore procedures for both volumes before onboarding real student data.

## Important
- Existing SQLite databases are not automatically migrated by `create_all`. Back up the database before changing models.
- The `/test-data` and legacy `/students/import` routers are intentionally not mounted; they are not safe for real account provisioning.
- Counsellors see only explicitly assigned students. A HOD must create these assignments before counsellor dashboards, counselling records, and agent workflows can access a student.
- Credit progress stays `PENDING_VERIFICATION` until the HOD saves a verified program type and completed-credit total.
- Legacy plaintext-password accounts are rejected by login and must be reset using the HOD provisioning flow.
- For containers, see `backend/Dockerfile` and the repository-root `docker-compose.yml`. Use HTTPS and a reverse proxy before exposing the API publicly.
- Configure and test production secrets, HTTPS, uploads, account provisioning and access rules before deployment.
- A Flutter frontend is present under `frontend/`; generate Android/iOS platform scaffolding using `flutter create . --platforms android,ios` as described in `frontend/README.md`.


### Production schema startup guard
Set `APP_ENV=production` and `AUTO_CREATE_TABLES=false` in the hosting environment. The API now refuses to start in production if automatic table creation is enabled. This prevents a production release from silently using `Base.metadata.create_all()` instead of reviewed migrations. For local development, use `APP_ENV=development` and `AUTO_CREATE_TABLES=true`.


## Production deployment checklist

Docker is an optional packaging method; it is not required to run the FastAPI backend. For a container deployment, the repository includes `backend/Dockerfile` and the root `docker-compose.yml`. For a platform that runs Python directly, use the same environment settings and start command below.

Before exposing the API publicly:

1. Provision a persistent database and persistent uploaded-file storage. Do not rely on the container filesystem for either.
2. Set `APP_ENV=production` and `AUTO_CREATE_TABLES=false`. Apply only reviewed Alembic migrations after a verified backup. Do not rely on startup `create_all()` in production.
3. Set `JWT_SECRET_KEY` to a unique, randomly generated value of at least 32 characters. Do not reuse the example secret or commit the real value.
4. Set `DATABASE_URL` to the actual persistent production database. The included Compose file currently selects SQLite in a named volume; this is a small-installation option, not a substitute for a managed database or tested backup strategy.
5. Set `CORS_ALLOWED_ORIGINS` to exact trusted web origins. Native mobile clients do not require browser CORS.
6. Terminate HTTPS at the hosting platform or a trusted reverse proxy. Do not expose a production login endpoint over plain HTTP.
7. Verify `/health/live` and `/health`, then test login and role-scoped access with non-production accounts.
8. Confirm backup and restore procedures for both database records and uploaded media. Store encrypted backups away from the application host.
9. Keep optional Ollama and Whisper dependencies disabled unless the deployment has enough memory, CPU and persistent model storage. The core API must not depend on an LLM being available.

Example environment (set through the hosting provider's secret/configuration panel, not committed to Git):

```text
APP_ENV=production
AUTO_CREATE_TABLES=false
JWT_SECRET_KEY=<unique-random-secret-at-least-32-characters>
DATABASE_URL=<persistent-production-database-url>
CORS_ALLOWED_ORIGINS=https://your-frontend-domain.example
```

Start command for a Python-hosting platform, executed from the `backend` directory:

```bash
uvicorn app.main:app --host 0.0.0.0 --port $PORT
```

The hosting provider must supply a persistent database, durable uploaded-file storage, HTTPS and environment variables. Confirm its current free-tier limits before choosing it; free hosting may sleep, impose usage limits, or remove ephemeral files.


## Image and voice message storage

Image and voice uploads use `app/services/file_storage.py`.

- Local development defaults to `STORAGE_BACKEND=local` and stores objects below `backend/uploads` (or `UPLOAD_ROOT` when configured).
- Hosted deployments should use `STORAGE_BACKEND=supabase` with a private Supabase Storage bucket, `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, and `SUPABASE_STORAGE_BUCKET`.
- The service-role key is server-only. Never place it in Flutter, commit it, or return public media URLs.
- API routes authorize the sender/receiver before reading private object bytes. Existing database paths under `uploads/images/` and `uploads/voice_messages/` are mapped to the corresponding object keys for backward compatibility.
- Configure the private bucket before enabling Supabase storage. Keep local storage for development only; the hosted API filesystem is ephemeral.


### Copy existing local message attachments before hosting migration

If the current database contains image or voice-message rows whose files are in `backend/uploads`, copy those files to the private Supabase bucket before switching the API to remote storage.

1. Back up the database and the complete `backend/uploads` directory.
2. Configure `STORAGE_BACKEND=supabase`, `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, and `SUPABASE_STORAGE_BUCKET` in the backend environment.
3. From the `backend` directory, preview the migration:

   ```powershell
   python scripts/migrate_local_media_to_supabase.py
   ```

4. Review every reported missing file. Do not continue if any referenced attachment is missing.
5. After verifying the backup and dry-run output, perform the copy:

   ```powershell
   python scripts/migrate_local_media_to_supabase.py --apply
   ```

The script does not delete local files or modify database rows. It supports repeat runs by using object upsert. Verify representative image and voice playback through the authenticated API before retiring the old storage. Keep the local backup until the hosted system has been verified.
