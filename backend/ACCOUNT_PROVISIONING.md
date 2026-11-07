# Account provisioning and first-login password change

## Current state

The provisioning script has already completed a dry run against the local database in the developer's environment and found 78 students. That dry run found zero counsellors because no counsellor workbook was passed. A dry run makes no database changes; no new accounts have been created by that command.

## Temporary login format

New student accounts use the registration number as username, e.g. `2300100026`; the initial password is `2300100026_password`.

Parent usernames are `PAR` plus the registration number, e.g. `PAR2300100026`; the initial password is `PAR2300100026_password`.

Counsellor usernames are employee IDs from the counsellor workbook; the initial password is `<employee_id>_password`.

Temporary passwords are bcrypt-hashed and never printed or saved in a credentials file. Newly created accounts must change their password on first login. These predictable ID-based passwords are only suitable for a controlled demo.

## Provisioning workflow

Run these commands from the `backend` directory after backing up `college.db`.

First, preview student/parent accounts and provide the counsellor workbook:

```powershell
python scripts/provision_accounts.py
python scripts/provision_accounts.py --counsellors "C:\path\to\hod_counsellor_details_prefilled.xlsx"
```

The script tries to detect common employee-ID and name headings automatically, including `Employee ID`, `Emp ID`, `Staff ID`, `Faculty ID`, and `Counsellor Name`. If your workbook uses different headings, pass their exact names:

```powershell
python scripts/provision_accounts.py --counsellors "C:\path\to\hod_counsellor_details_prefilled.xlsx" --employee-id-column "Exact Employee ID Heading" --name-column "Exact Name Heading"
```

Only after reviewing the dry-run output and backing up the database, apply the accounts:

```powershell
python scripts/provision_accounts.py --apply --counsellors "C:\path\to\hod_counsellor_details_prefilled.xlsx"
```

The script refuses to apply a full provisioning run if no counsellor file is supplied. If you intentionally want to create only student and parent accounts first, use the explicit opt-in:

```powershell
python scripts/provision_accounts.py --apply --students-parents-only
```

This opt-in skips counsellor accounts; use the full command later to provision counsellors. Existing accounts are not assigned a new password by default. The script validates IDs and roles before writing, uses a transaction, and rolls back on failure.

## Password change API

Login: `POST /auth/login`. The response includes `must_change_password`.

Change password: `POST /auth/change-password` with a valid bearer token and JSON body:

```json
{
  "current_password": "temporary password",
  "new_password": "your new password"
}
```

The new password must be at least 12 characters and different from the current password. On success, the password is bcrypt-hashed and the first-login flag is cleared.

While `must_change_password` is true, normal protected endpoints using the shared `get_current_user` / `require_role` dependencies return HTTP 403 with error code `PASSWORD_CHANGE_REQUIRED`. The password-change endpoint remains available so users can complete the required step. Any route using custom authentication must also enforce the same flag.

## Authorized counsellor account recovery

If a counsellor cannot authenticate with the expected initial credential, do not inspect or disclose the stored password hash. The ID-based initial-password convention does not prove which credential is currently set. An authorized HOD can recover the verified counsellor account using `POST /hod/provision-account` with role `counsellor`, the verified 4-digit employee ID, the counsellor's verified name, and department `Internet of Things`.

Generate a unique, high-entropy one-time password locally using an approved password manager or secret generator. Do not reuse the ID-based initial-password convention. Provide the one-time password to the counsellor over a separate approved secure channel. The endpoint stores only a bcrypt hash and marks the account `must_change_password`; after signing in, the counsellor must change it before accessing the dashboard. The reset changes no student assignments. Never send the reset password in email, chat, logs, source control, or a shared terminal transcript.

## Existing SQLite databases

On application startup, a missing `must_change_password` column is added to the existing SQLite `users` table. Existing accounts default to false; the provisioning script enables the flag for newly created accounts.
