# Agentic College Management System

A FastAPI backend and Flutter frontend for attendance monitoring and student support in the IoT department.

## Repository layout
- `backend/`: FastAPI, SQLAlchemy, SQLite, attendance import, role-based dashboards, messaging, and attendance agent.
- `frontend/`: Flutter app for student, parent, counsellor, and HOD roles.
- `docker-compose.yml`: local container setup with persistent database and upload volumes.

## Run the backend locally
1. Install Python 3.11+.
2. In PowerShell, run:
   ```powershell
   cd backend
   python -m venv venv
   .\venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   Copy-Item .env.example .env
   ```
3. Edit `backend/.env`; replace the JWT secret with a strong random value and never commit the real `.env`.
4. Run `uvicorn app.main:app --reload` from `backend`.
5. Open http://127.0.0.1:8000/docs.

## Run the Flutter app
Install Flutter stable, then:
```bash
cd frontend
flutter create . --platforms android,ios
flutter pub get
flutter run --dart-define=API_BASE_URL=http://10.0.2.2:8000
```
The Android emulator uses `10.0.2.2` to reach the host computer. A physical phone needs the computer's LAN IP and both devices on the same network.

## Run with Docker Compose
Create `backend/.env` from `backend/.env.example` and set a strong `JWT_SECRET_KEY`, then from the repository root:
```bash
docker compose up --build -d
docker compose ps
```
The API is exposed on port 8000. Compose persists SQLite data and uploaded files in named volumes. Use HTTPS and a reverse proxy before exposing the API to the internet.

## Important setup and privacy notes
- Account provisioning requires a HOD login and verified student/staff data. No employee IDs or credit totals are invented.
- Student login ID must equal the registration number; parent login ID must be `PAR_<registration_number>`; counsellor IDs must be the verified 4-digit employee IDs.
- New passwords are stored as bcrypt hashes. Legacy plaintext-password accounts are rejected and must be reset.
- Counsellor access requires an explicit HOD assignment.
- Degree-credit progress remains pending until the program type and completed credits are verified.
- Marks, grades, backlogs, course registration, faculty management, and faculty-course mapping are intentionally excluded.
- The Flutter app is an initial functional dashboard, not a production-certified release. See `frontend/README.md` for remaining UI gaps.
