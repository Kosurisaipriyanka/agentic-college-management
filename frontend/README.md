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

### Windows desktop setup (one-time)
The repository does not store generated Windows runner files. On Windows, install Visual Studio with the **Desktop development with C++** workload. After your local Git changes are synchronized, open PowerShell in this folder and run:

```powershell
flutter create --platforms=windows .
flutter doctor -v
flutter run -d windows --dart-define=API_BASE_URL=http://127.0.0.1:8000
```

The Windows runner must be generated locally. Do not run `flutter create` while Git reports unresolved merge conflicts. Desktop plugin support can vary, so verify voice recording and secure storage on your own Windows machine.

## Platform permissions for voice features
- Android: microphone recording uses the `RECORD_AUDIO` permission in `android/app/src/main/AndroidManifest.xml`.
- Web: voice recording requires a current browser with MediaRecorder and microphone support. Browsers only grant microphone access on `localhost` or a secure HTTPS origin; allow the microphone when prompted. Web recordings are uploaded as WebM/Opus, while Android recordings use M4A/AAC.
- iOS: in `ios/Runner/Info.plist`, add `NSMicrophoneUsageDescription` and `NSSpeechRecognitionUsageDescription` with clear explanations of why the app records audio and transcribes speech.
- Speech recognition depends on the device's installed speech service and Telugu support.

## Current screens
- Login using the FastAPI JWT endpoint; token is stored with secure storage.
- Student and parent attendance and degree-credit status.
- Counsellor assigned-student list.
- HOD IoT student/risk summary and CSV/XLSX attendance import.
- Parent/counsellor text messaging with Telugu speech-to-text input, voice recording, playback, and transcription.
- Counsellor/HOD attendance AI assistant for creating and reviewing parent-message drafts.

## Backend
Start FastAPI from the `backend` folder using the backend README instructions. Android emulators use `http://10.0.2.2:8000` automatically; desktop and iOS simulators use `http://127.0.0.1:8000`. For a physical Android phone, set `API_BASE_URL` to the backend computer's reachable LAN IP with `--dart-define=API_BASE_URL=http://<LAN-IP>:8000`.

## Important limitations
- Existing accounts must be securely provisioned before login. Legacy plaintext-password accounts are rejected and must be reset by the HOD/admin.
- Counsellor screens show only students explicitly assigned through the HOD API.
- Credit progress displays as pending until verified program type and completed credits are saved by the HOD.
- Full conversation threading and HOD staff management beyond student/parent/counsellor account provisioning are not included yet.
- Speech recognition depends on the device's installed speech service and Telugu support.
