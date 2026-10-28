# Agentic College Management System

FastAPI backend for student, parent, counsellor and HOD attendance workflows.

## Included
- JWT-based login and role checks
- Attendance dashboards and CSV/XLSX attendance sync
- Parent/counsellor text and voice messaging, counselling notes, and secure HOD/counsellor-to-parent image messages
- HOD attendance risk summaries, import history, and counsellor assignment management
- Degree-credit progress with explicit pending verification and HOD updates
- Human-in-the-loop attendance agent: verified database facts, deterministic risk rules, conditional lightweight local Ollama wording, and staff review

## Attendance import file format
The HOD attendance upload requires these columns: `student_uni_id`, `coursecode`, and `attendance_percentage`. To calculate weighted overall attendance correctly, include at least one complete matching class-count pair from the ERP export: `l_actual_conducted` with `l_attended`, `t_actual_conducted` with `t_attended`, `p_actual_conducted` with `p_attended`, or `s_actual_conducted` with `s_attended`. If a count column is present, its matching column must also be present. Upload one course file at a time and review skipped-row errors.

## Intentionally excluded
Marks/grades, backlog records or predictions, course-registration data/features, faculty-management details, and faculty-course mapping.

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
- `POST /hod/import-counsellor-mapping/preview`: HOD previews proposed counsellor account and assignment changes from the `Student_Counsellor_Map` sheet. This endpoint does not write to the database or generate credentials; it returns a confirmation token valid for 15 minutes.
- `POST /hod/import-counsellor-mapping`: HOD applies the exact previewed workbook and database plan by submitting the workbook and `confirmation_token` as multipart form fields. The token is bound to the previewing HOD and plan, expires after 15 minutes, and can be used only once. Token consumption and the import share one transaction: failures roll back both, so a failed import does not consume the token. Preview again if the plan or workbook changes. Blank employee IDs can propose removing an existing assignment, which occurs only on confirmed apply. Invalid or conflicting IDs are unresolved and never remove assignments. Changes are committed atomically, and newly created account credentials are returned only after successful apply.
- `POST /hod/provision-account`: HOD securely creates/resets a student, parent, or counsellor account using verified IDs; passwords must be at least 12 characters and are stored as bcrypt hashes.
- `POST /hod/assign-counsellor`: HOD assigns a student to a counsellor using their existing account ID.
- `GET /credits/{student_registration_number}`: authorized dashboard credit progress.
- `PUT /credits/{student_registration_number}`: HOD updates verified program type and completed-credit total.
- `POST /messages/send-image`: HOD or assigned counsellor sends an image to the parent linked to an IoT student.
- `GET /messages/image/{image_message_id}`: authenticated sender or receiver retrieves an image.
- `GET /messages/images/received`: parent sees received images; HOD/counsellor see images they sent.
- Voice endpoints under `/voice-messages` support upload, inbox, authenticated playback, Telugu/English transcription, and transcript review.

## Important
- Existing SQLite databases are not automatically migrated by `create_all`. Back up the database before changing models.
- The `/test-data` and legacy `/students/import` routers are intentionally not mounted; they are not safe for real account provisioning.
- Counsellors see only explicitly assigned students. A HOD must create these assignments before counsellor dashboards, counselling records, and agent workflows can access a student.
- Credit progress stays `PENDING_VERIFICATION` until the HOD saves a verified program type and completed-credit total.
- Legacy plaintext-password accounts are rejected by login and must be reset using the HOD provisioning flow.
- For containers, see `backend/Dockerfile` and the repository-root `docker-compose.yml`. Use HTTPS and a reverse proxy before exposing the API publicly.
- Configure and test production secrets, HTTPS, uploads, account provisioning and access rules before deployment.
- A Flutter frontend is present under `frontend/`; generate Android/iOS platform scaffolding using `flutter create . --platforms android,ios` as described in `frontend/README.md`.
