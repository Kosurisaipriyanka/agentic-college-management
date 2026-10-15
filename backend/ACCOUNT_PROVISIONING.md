# Account provisioning and first-login password change

## Temporary login format

New student accounts use the registration number as username, e.g. `2300100026`; the initial password is `2300100026_password`.

Parent usernames are `PAR` plus the registration number, e.g. `PAR2300100026`; the initial password is `PAR2300100026_password`.

Counsellor usernames are employee IDs from the counsellor workbook; the initial password is `<employee_id>_password`.

Temporary passwords are bcrypt-hashed and never written to files or printed by the script. New accounts must change their password on first login. These ID-based passwords are for controlled demos only.

## Provisioning

Run from the backend directory after backing up `college.db`:

```powershell
python scripts/provision_accounts.py
python scripts/provision_accounts.py --counsellors "C:\path\to\counsellors.xlsx" --employee-id-column "Employee ID" --name-column "Name"
python scripts/provision_accounts.py --apply --counsellors "C:\path\to\counsellors.xlsx" --employee-id-column "Employee ID" --name-column "Name"
```

The first command is a dry run and makes no database changes. Student and parent accounts are based on the students already in SQLite. Counsellor accounts are only created from the supplied employee list. Use the exact column names present in that file. The script does not reset credentials for accounts that already exist.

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

While `must_change_password` is true, normal protected endpoints return HTTP 403 with error code `PASSWORD_CHANGE_REQUIRED`. The password-change endpoint remains available so users can complete the required step.

## Existing databases

On application startup, a missing `must_change_password` column is added to the existing SQLite `users` table. Existing accounts default to false; the provisioning script enables the flag for new accounts only.
