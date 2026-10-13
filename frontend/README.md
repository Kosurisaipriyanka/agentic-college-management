# Flutter frontend

This folder contains the Flutter role dashboards for the Agentic College Management System.

## Requirements
- Flutter stable and Dart SDK compatible with the version in `pubspec.yaml`
- The FastAPI backend running and reachable from your device
- An account provisioned by the college HOD/admin

## Generate platform folders and run
From this folder:

```bash
flutter create . --platforms android,ios
flutter pub get
flutter run --dart-define=API_BASE_URL=http://10.0.2.2:8000
```

Use `http://10.0.2.2:8000` for the Android emulator, `http://127.0.0.1:8000` for desktop/iOS simulator, or your computer's LAN IP for a physical phone. The phone and backend computer must be on the same network. Do not use a public server URL over plain HTTP.

## Current screens
- Login using the FastAPI JWT endpoint; token is stored with secure storage.
- Student and parent attendance and degree-credit status.
- Counsellor assigned-student list.
- HOD IoT student/risk summary and CSV/XLSX attendance import.
- HOD/counsellor image messages to a linked student's parent.
- Parent/counsellor text messaging with Telugu speech-to-text input.

## Backend
Start FastAPI from the `backend` folder using the backend README instructions. The API defaults to the Android emulator address from Flutter. For a real phone, set `API_BASE_URL` to the backend computer's reachable LAN IP.

## Important limitations
- Existing accounts must be securely provisioned before login. Legacy plaintext-password accounts are rejected and must be reset by the HOD/admin.
- Counsellor screens show only students explicitly assigned through the HOD API.
- Credit progress displays as pending until verified program type and completed credits are saved by the HOD.
- The current frontend does not yet include a full message inbox/conversation history, voice recording/playback, a HOD credit-edit screen, or a counsellor-assignment management screen. Use the documented APIs in Swagger for those administrative operations until those screens are added.
- Speech recognition depends on the device's installed speech service and Telugu support.
