# Agentic College Management System

FastAPI backend for student, parent, counsellor and HOD attendance workflows.

## Included
- JWT-based login and role checks
- Attendance dashboards and CSV/XLSX attendance sync
- Parent/counsellor messaging, counselling notes and voice-message support
- HOD attendance risk summaries and import history
- Human-in-the-loop attendance agent: verified database facts, deterministic risk rules, optional local Ollama wording, and staff review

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

## Optional local LLM
Install Ollama separately and pull the model configured in `.env` (default `qwen3:4b`). If Ollama is unavailable, the workflow uses a rule-based draft. The model does not calculate attendance or send messages. The API only drafts; staff must review and send through the messaging workflow.

## Agent endpoints
- `GET /agent/attendance/{student_registration_number}`: attendance summary.
- `POST /agent/attendance/{student_registration_number}/draft-parent-message`: HOD/counsellor-only draft; human approval is required.

## Important
- Existing SQLite databases are not automatically migrated by `create_all`. Back up the database before changing models.
- Configure and test production secrets, HTTPS, uploads, account provisioning and access rules before deployment.
- A Flutter frontend is not currently present in this repository branch.
