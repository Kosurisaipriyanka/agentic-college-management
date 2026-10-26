# Flutter Frontend

Flutter app for Agentic College Management. The FastAPI backend lives in `backend/`.

## 1. Install dependencies

From this folder, run:

```powershell
flutter pub get
flutter analyze
flutter test
```

## 2. Configure the backend URL

Both `ApiService` and `DashboardService` read the same Dart compile-time setting: `API_BASE_URL`. The default is `http://127.0.0.1:8000`, which is suitable when running the Flutter desktop app on the same computer as the backend.

Choose the URL for the device running the Flutter app:

- **Windows/Linux/macOS desktop, same computer as backend:** `http://127.0.0.1:8000`
- **Android Studio emulator:** `http://10.0.2.2:8000`
- **Physical phone:** use the computer's LAN IPv4 address, for example `http://192.168.1.20:8000` (replace the example with your computer's actual address). Keep the phone and computer on the same Wi-Fi network and allow the backend port through the computer firewall if needed.

Start FastAPI before launching Flutter. Run the backend from the repository's `backend` folder:

```powershell
.\venv\Scripts\Activate.ps1
uvicorn app.main:app --reload --host 0.0.0.0
```

For local development, start Flutter with the matching URL. From the `frontend` folder:

```powershell
# Windows desktop / same computer
flutter run -d windows --dart-define=API_BASE_URL=http://127.0.0.1:8000

# Android emulator
flutter run --dart-define=API_BASE_URL=http://10.0.2.2:8000
```

For a physical phone, replace the URL with your computer's LAN address. Do not use `0.0.0.0` as the URL in Flutter; it is a server bind address, not a client destination.

## 3. Security notes

- Do not commit `.env`, database files, real account passwords, or imported student spreadsheets.
- Use HTTPS and an appropriately secured deployment for production. The HTTP URLs above are for local development only.
- The app stores the bearer token using `flutter_secure_storage` and removes it on logout.

## 4. Current verification status

GitHub Actions runs `flutter pub get` and `flutter analyze` for frontend changes. A green workflow means static analysis passed; it does not replace testing the app against a running backend. Run `flutter test` locally as widget tests are added.
