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
- Android: in `android/app/src/main/AndroidManifest.xml`, add `<uses-permission android:name="android.permission.RECORD_AUDIO" />` above the `<application>` element.
- iOS: in `ios/Runner/Info.plist`, add `NSMicrophoneUsageDescription` and `NSSpeechRecognitionUsageDescription` with clear explanations of why the app records audio and transcribes speech.
- Speech recognition depends on the device's installed speech service and Telugu support.

## Current screens
- Login using the FastAPI JWT endpoint; token is stored with secure storage.
- Student and parent attendance and degree-credit status.
- Counsellor assigned-student list.
- HOD IoT student/risk summary and CSV/XLSX attendance import.
- HOD/counsellor image messages to a linked student's parent.
- Parent/counsellor text messaging with Telugu speech-to-text input, voice recording, playback, and transcription.
- Authenticated image inbox/viewer for parents and image history for staff.

## Backend
Start FastAPI from the `backend` folder using the backend README instructions. The API defaults to the Android emulator address from Flutter. For a real phone, set `API_BASE_URL` to the backend computer's reachable LAN IP.

## Important limitations
- Existing accounts must be securely provisioned before login. Legacy plaintext-password accounts are rejected and must be reset by the HOD/admin.
- Counsellor screens show only students explicitly assigned through the HOD API.
- Credit progress displays as pending until verified program type and completed credits are saved by the HOD.
- Full conversation threading and HOD staff management beyond student/parent/counsellor account provisioning are not included yet.
- Speech recognition depends on the device's installed speech service and Telugu support.

## Android release build and deployment

Build an Android release APK with the HTTPS URL of the deployed backend:
```powershell
flutter build apk --release --dart-define=API_BASE_URL=https://YOUR-BACKEND-HOST
```
Replace the example host with the actual backend domain. Do not use localhost, 127.0.0.1, or 10.0.2.2 in a release build. The API URL is compiled into the APK; rebuild when it changes.

Deployment checklist:
- Deploy FastAPI first and verify `/health` returns HTTP 200.
- Set a unique strong `JWT_SECRET_KEY` in hosting secrets.
- Configure `DATABASE_URL` for the chosen persistent database.
- Configure `CORS_ALLOWED_ORIGINS` only for trusted browser frontend domains; native Flutter apps do not use browser CORS.
- Use HTTPS and durable storage for uploaded images and voice messages.
- Apply reviewed database migrations before deploying a schema-dependent release.
- Test login and each role's key workflows on a real device before distributing the APK.

**Hosting warning:** Do not store the live SQLite database or uploads on an ephemeral free-service filesystem. Files can disappear on restart or redeploy. Use persistent storage or a host that explicitly provides durable disks. A PostgreSQL deployment also requires a PostgreSQL driver and reviewed migrations; changing only `DATABASE_URL` is not enough.


## API URL configuration for release builds

The `API_BASE_URL` value is compiled into the Flutter app. Choose the correct URL for the device:

- Android emulator: `http://10.0.2.2:8000` (the emulator's route to the development computer).
- Physical Android phone on the same trusted Wi-Fi: `http://COMPUTER-LAN-IP:8000`. Start Uvicorn with `--host 0.0.0.0` and allow the port only on the private network.
- Production: the deployed API's HTTPS origin, for example `https://YOUR-API-DOMAIN`.

Production APK command:

```powershell
flutter build apk --release --dart-define=API_BASE_URL=https://YOUR-API-DOMAIN
```

For local emulator builds:

```powershell
flutter build apk --debug --dart-define=API_BASE_URL=http://10.0.2.2:8000
```

Do not ship a release APK using `localhost`, `10.0.2.2`, or a developer machine's LAN IP. Confirm `https://YOUR-API-DOMAIN/health` is healthy before creating the production APK. Set the backend's `CORS_ALLOWED_ORIGINS` to the exact web frontend origin if a Flutter web client is deployed.

Never place JWT secrets, database credentials, or server-side secrets in Flutter build defines. The API URL is public client configuration.
