# Agentic College Management System

A role-based college management application for the IoT department, built with a FastAPI backend and Flutter frontend. It supports attendance monitoring, student support, and an academic-record workflow for HODs, counsellors, students, and parents.

## Repository layout
- `backend/`: FastAPI, SQLAlchemy, SQLite, authentication, attendance, academic records/imports, messaging, and the attendance-agent workflow.
- `frontend/`: Flutter application with role-based dashboards and academic screens.
- `docker-compose.yml`: local container setup with persistent database and upload volumes.

## Current capabilities

### Shared and role-based features
- JWT authentication and role checks for HOD, counsellor, student, and parent accounts.
- Student roster and course/subject data imports.
- Attendance dashboards and HOD attendance CSV/XLSX imports.
- Parent-child links and counsellor-student assignments with access checks.
- Parent/counsellor messaging, voice messages, and HOD/counsellor-to-parent image messages.
- Attendance assistant workflow that drafts parent messages for staff review; it does not send automatically.

### Academic workflows
- Academic profiles and course catalogue management with audit records.
- SRC registration import with preview, validation, approval, and preservation of source component rows.
- Assessment marks import and review endpoints.
- Official university result evidence import, retaining original result cells and source references.
- Read-only reconciliation of registrations against official result evidence.
- Specialization curriculum mappings and completed specialization-course evidence imports.
- HOD academic overview with student search, filters, registrations, marks, official result evidence, backlog and detention summaries.
- Audited backlog/detention history and academic-category change history.
- Degree-credit progress display and HOD updates for verified Regular and Honors records.

### Agentic AI capabilities
- Attendance agent calculates attendance from attended/conducted class counts and prepares parent-message drafts for staff review.
- Student-support assistant answers attendance, verified-credit, academic-record, and profile questions from persisted records.
- Course tutor finds registered courses and displays available assessment records; it does not invent syllabus or grading information.
- Student risk agent reports explainable attendance and verified active-backlog signals, and flags unverified credit progress.
- Department reporting agent aggregates attendance categories, verified backlog records, and credit-verification status by study year.
- Deterministic orchestrator routes student-support questions to the relevant support capability.
- HOD-only risk and department-report endpoints are protected by role checks. Student record access is scoped to the student, linked parent, assigned counsellor, or HOD for IoT records.
- These initial agents are deterministic and database-grounded; they do not require paid LLM APIs. Risk signals and reports are review aids, not automated decisions.

## Data integrity and limitations
- Missing or unverified values are not guessed. Official result evidence is kept distinct from marks, registrations, backlogs, and eligibility decisions.
- A mismatch in registration/result reconciliation is a review item, not proof of a backlog or failed course.
- Degree-credit progress remains pending until the student's program type and completed-credit total are verified by the HOD. The current configured totals are Regular 165 and Honors 190; other pathways must not be assigned an assumed total.
- Academic import workflows require the supplied university workbook formats and verified student/course master records. Preview and approval steps should be completed before importing.
- Attendance data must be exported from the university ERP and uploaded; direct ERP integration is not available.
- Faculty management and faculty-course mapping are not included in the current scope.
- The app and CI checks are development validation, not production certification. Configure secure secrets, HTTPS, backups, database migrations, upload controls, and deployment monitoring before public use.

## Run the backend locally
1. Install Python 3.11+.
2. In PowerShell:
   ```powershell
   cd backend
   python -m venv venv
   .\\venv\\Scripts\\Activate.ps1
   pip install -r requirements.txt
   Copy-Item .env.example .env
   ```
3. Edit `backend/.env`; set a strong random JWT secret. Never commit the real `.env`.
4. Start the API from the `backend` directory:
   ```powershell
   uvicorn app.main:app --reload
   ```
5. Open http://127.0.0.1:8000/docs.

## Run the Flutter app
Install Flutter stable, then from the `frontend` directory:
```bash
flutter create . --platforms android,ios
flutter pub get
flutter run --dart-define=API_BASE_URL=http://10.0.2.2:8000
```
The Android emulator uses `10.0.2.2` to reach the host computer. A physical phone needs the computer's LAN IP and both devices on the same network. See `frontend/README.md` for platform-specific setup and permissions.

## Run with Docker Compose
Create `backend/.env` from `backend/.env.example` and set a strong `JWT_SECRET_KEY`, then run from the repository root:
```bash
docker compose up --build -d
docker compose ps
```
The API is exposed on port 8000. Compose persists SQLite data and uploaded files in named volumes. Use HTTPS and a reverse proxy before exposing the API to the internet.

## Security and account setup
- Accounts must be provisioned using verified student/staff information by the HOD/admin.
- Student login IDs use registration numbers; parent and counsellor IDs must follow the verified provisioning rules in `backend/README.md`.
- Passwords are stored as bcrypt hashes. Legacy plaintext-password accounts are rejected and must be reset.
- Counsellor access requires an explicit HOD assignment.
- Do not commit passwords, API keys, JWT secrets, private student data, or original university data files.

## Validation
GitHub Actions runs backend tests and Flutter analysis, tests, and a debug APK build for the configured development branches. A passing CI run validates those checks only; it does not mean the app has been deployed or approved for production.


## Production Flutter build
See `frontend/README.md` for the Android release build command, HTTPS backend configuration, persistent storage requirements, and deployment checklist. Build the APK only after the backend is deployed and its HTTPS health endpoint is reachable.
