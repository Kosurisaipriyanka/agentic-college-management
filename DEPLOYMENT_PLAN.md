# Free deployment plan (prototype/demo)

This plan is for a no-cost demonstration deployment, not a production service for university records. Free plans can pause, sleep, impose quotas, or change their terms. Do not place real student personal data on a free-tier deployment without university approval and a reviewed privacy/security assessment.

## Proposed hosting layout

| Component | Proposed service | Reason / constraint |
|---|---|---|
| FastAPI API | Render Free Web Service | Supports Python web services and HTTPS, but sleeps after 15 minutes without traffic; cold starts can take about a minute. Its filesystem is ephemeral. |
| PostgreSQL | Supabase Free Postgres | SQLAlchemy can connect using a PostgreSQL URL. Free plan currently includes 500 MB database and pauses projects after one week of inactivity. |
| Image and voice files | Supabase Storage | Keep uploaded media out of the API container filesystem. Free plan currently lists 1 GB file storage. |
| Flutter Android | Build APK locally / GitHub Actions artifact | APK uses the deployed API HTTPS URL via `API_BASE_URL`. |
| Flutter Web (optional) | Render Static Site | Static hosting is separate from the FastAPI service; configure the exact web origin in API CORS settings. |

Official plan references (re-check before setup):
- Render free service limitations: https://render.com/docs/free
- Supabase pricing and quotas: https://supabase.com/pricing

The Render free service is suitable for a demo only: it sleeps when idle, and local SQLite/upload files disappear on restart, spin-down or redeploy. A free Render Postgres database is not a long-term option because it expires after 30 days. Do not use a Render local SQLite database or the local upload directories as the only copy of data.

Supabase Free is also not a guaranteed always-on production database: projects can pause after a week of inactivity, and the free plan does not include automatic backups. Export and test backups separately.

## Required code work before deployment

These are blockers, not completed tasks:

1. Implement a tested storage adapter for image and voice uploads that writes to Supabase Storage in production and keeps local filesystem storage for development.
2. Update image/audio download and audio transcription flows to read from the selected storage backend. Preserve authorization checks before returning file bytes.
3. Add tests for upload, download, missing objects, storage errors, and access denial. Do not return public bucket URLs for private student communication files.
4. Complete and review an Alembic baseline and migrations against a disposable copy of the actual SQLite database. Verify table definitions, foreign keys, indexes, uniqueness, nullability and data preservation.
5. Test the PostgreSQL dialect with the complete backend test suite and representative imports before migrating any real data.
6. Configure secrets in hosting dashboards only: `JWT_SECRET_KEY`, `DATABASE_URL`, `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, private bucket name, and exact `CORS_ALLOWED_ORIGINS`. Never commit these values or place server secrets in Flutter.
7. Add a tested backup/export and restore process for both Postgres data and stored media.

## Deployment order

1. Finish storage adapter and storage tests.
2. Create Supabase project, private media bucket and database only when the user is ready to provide/configure account access.
3. Review and apply the Alembic migration to the empty Supabase database.
4. Deploy FastAPI to Render and configure its environment variables.
5. Verify `/health/live`, `/health`, authentication, role restrictions, imports and media access.
6. Build the Android release APK with the final Render HTTPS API URL.
7. Run a final end-to-end test using synthetic data only.

## User intervention needed later

Account-owner actions will be needed to create/configure the hosting projects, set secrets, create the private storage bucket, and approve the final deployment. No passwords, tokens or service-role keys should be sent in chat; enter them directly in the provider's secure dashboard.
