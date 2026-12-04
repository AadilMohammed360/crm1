# Django: SQLite to PostgreSQL, Neon, and Render

This guide records the workflow for taking a Django project from its default SQLite database, testing it against local PostgreSQL, moving its schema (and, if needed, data) to Neon, and deploying the web app to Render.

> [!CAUTION]
> **Before trying to log in to the deployed site, create a Django superuser in the Neon database that Render will use.** A superuser created while Django points at SQLite or local PostgreSQL exists only in that database; migrations do not copy users or other rows. If you forget, you are not permanently locked out: create the user against Neon or run `python manage.py createsuperuser` from a Render shell if available. Until you do, you will be stuck at the admin login without a working account. Keep the username and password in a password manager, never in this file or Git.
>
> This creates an account for Django admin and Django authentication. It does not create customer records required by a separate app-specific login flow.

## 1. Prepare the Django project

1. Activate the project's virtual environment in PowerShell:

   ```powershell
   .\.venv\Scripts\Activate.ps1
   ```

2. Install the pinned dependencies and confirm Django can load the project:

   ```powershell
   python -m pip install -r requirements.txt
   python manage.py check
   ```

3. Make model changes first, then generate and review migrations:

   ```powershell
   python manage.py makemigrations
   python manage.py showmigrations
   ```

   Commit the migration files with the code. Do not delete or regenerate migrations just to make a database appear current.

4. Confirm there is no unrecorded model change:

   ```powershell
   python manage.py makemigrations --check --dry-run
   ```

5. Keep credentials out of source control. Use ignored `.env` or `.env.local` files for local secrets, and keep `.env.example` limited to safe placeholders. Do not commit database URLs, passwords, Django secret keys, or exported customer data.

In this project, [settings.py](crm1/settings.py) loads `.env.local` before `.env`, uses SQLite when `DATABASE_URL` is absent, and uses PostgreSQL when it is set.

## 2. Test migrations against local PostgreSQL

1. Install/start PostgreSQL and open pgAdmin 4.
2. Create a development login role and an empty database owned by that role. Note the host, port, database name, and role for local configuration; keep the password private.
3. Set `DATABASE_URL` in the ignored `.env.local` to the local PostgreSQL URL. Use the actual database, role, and password for your machine; URL-encode special characters in the password if required.
4. Run Django's checks and apply the existing migration files to the local PostgreSQL database:

   ```powershell
   python manage.py check
   python manage.py makemigrations --check --dry-run
   python manage.py migrate
   python manage.py showmigrations
   ```

5. In pgAdmin, connect to that database and confirm Django's tables (including `django_migrations`) were created. Test the app's important pages and database-backed features locally.
6. If needed, create a **local-development** superuser and test `/admin/`:

   ```powershell
   python manage.py createsuperuser
   ```

   This account belongs only to the database selected by `DATABASE_URL`.

### Schema migrations are not data transfer

`makemigrations` creates versioned schema-change files; `migrate` applies them to the currently configured database. Neither command copies rows from SQLite to PostgreSQL.

If existing SQLite records must be retained, make a backup first and plan a separate data transfer. A Django fixture can work for a small app, but test it against a disposable PostgreSQL database before relying on it:

```powershell
python manage.py dumpdata --natural-foreign --natural-primary --exclude=contenttypes --exclude=auth.permission --exclude=sessions --indent 2 --output "$env:TEMP\crm1-data.json"
```

After applying migrations to the destination database, load the fixture while Django is configured to use that destination:

```powershell
python manage.py loaddata "$env:TEMP\crm1-data.json"
```

Keep the fixture outside the repository and private; it can contain personal data and password hashes. For a larger or production database, use a database migration/backup tool appropriate to the source and destination instead. Uploaded files are separate from database rows and need their own migration plan.

## 3. Create and validate the Neon database

1. Create a Neon project and select an available region close to the Render web service. Neon project regions cannot be changed in place; moving later requires creating a new project and migrating.
2. In Neon Console, use **Connect** to get:
   - a **pooled** connection URL for Django's runtime (`DATABASE_URL`; the hostname includes `-pooler`);
   - a **direct** connection URL for schema migrations (`MIGRATIONS_DATABASE_URL`; the hostname has no `-pooler`).
3. Put the URLs in the ignored local `.env.local` for local testing. Never paste them into GitHub, this guide, or chat.
4. For a local migration command, `DATABASE_URL` must point to the database you intend to change. Temporarily set it to the direct Neon URL while running migrations, or use the pooled URL if that is the connection you have tested; then restore the pooled URL for runtime testing.
5. Run checks and apply the migrations to Neon:

   ```powershell
   python manage.py check
   python manage.py makemigrations --check --dry-run
   python manage.py migrate
   python manage.py showmigrations
   ```

6. Confirm in Neon Console that the expected branch/database is selected and the migrations are applied. If you need SQLite or local PostgreSQL data, transfer it separately; applying migrations alone will not move it.

## 4. Create the production superuser on Neon

Do this after Neon migrations and **before relying on the deployed login**. Ensure `DATABASE_URL` in `.env.local` points to the Neon project Render will use, then run:

```powershell
python manage.py createsuperuser
```

Use the production database, not SQLite or the local PostgreSQL database. The command prompts for the username and password; do not put those values in a command, source file, or Git. If the deployed app uses a separate customer login, create the required customer account/data as well.

For this project, the user signal creates missing role groups: new superusers receive the `admin` group, while regular signups receive the `customer` group and profile. If an earlier `createsuperuser` attempt failed with `Group.DoesNotExist`, the user row may still have been saved before the signal failed. Check whether it exists before retrying; save the existing superuser once with the fixed signal to assign its admin group.

## 5. Push the deployment-ready project to GitHub

1. Confirm required deployment files are present:
   - `requirements.txt` contains the production dependencies, including Django, `gunicorn`, `psycopg`, `dj-database-url`, and WhiteNoise.
   - `.python-version` selects the tested Python version.
   - `build.sh` installs dependencies, collects static files, and runs migrations.
   - `settings.py` reads secrets and database configuration from environment variables.
2. Check that `.env`, `.env.local`, local database files, virtual environments, collected static files, and private data exports are ignored.
3. Review the exact files being staged and the staged diff. Stage source code, configuration templates, and migration files only; never stage real `.env` files or database exports.
4. Commit and push the verified changes to the branch Render will deploy.

## 6. Create the Render Web Service

1. In Render, create a **Web Service** and connect the GitHub repository.
2. Select the deployment branch. Leave **Root Directory** blank when the repository root is this Django project.
3. Set:

   **Build Command**

   ```text
   bash build.sh
   ```

   **Start Command**

   ```text
   gunicorn crm1.wsgi:application --bind 0.0.0.0:$PORT
   ```

4. Add these environment variables in Render's Environment section:

   | Key | Value |
   | --- | --- |
   | `DEBUG` | `false` |
   | `SECRET_KEY` | Generate a new production secret in Render |
   | `ALLOWED_HOSTS` | Render hostname only, e.g. `your-service.onrender.com` |
   | `CSRF_TRUSTED_ORIGINS` | HTTPS origin, e.g. `https://your-service.onrender.com` |
   | `DATABASE_URL` | Neon pooled connection URL |
   | `MIGRATIONS_DATABASE_URL` | Neon direct connection URL |

   Replace the example hostname with the actual Render service hostname. If it is not known yet, add the hostname and CSRF origin after Render assigns the service URL. Add SMTP variables such as `EMAIL_HOST_USER` and `EMAIL_HOST_PASSWORD` only if the app needs email.

5. Do not upload `.env.local` or use **Add from .env**. Enter the required environment variables directly in Render. Do not put database URLs or secret values in chat.
6. The current [build.sh](build.sh) uses `MIGRATIONS_DATABASE_URL` for the deployment migration step when set, then falls back to `DATABASE_URL`. Keep the direct URL in Render for migrations and the pooled URL for normal app traffic.
7. Leave Secret Files, Health Check Path, and Pre-Deploy Command blank unless the app later needs them. This project has no `/healthz` route, and `build.sh` already performs migrations.
8. Choose a Render region close to the Neon region when possible, then deploy. Review the build and runtime logs for errors.

## 7. Verify the deployed app

1. Open the Render URL and confirm the page responds over HTTPS.
2. Test the login/admin URL with the production account created against Neon. If login fails, verify the Render `DATABASE_URL` points to the same Neon project where the account was created.
3. Check that static CSS/images load and that database-backed pages work.
4. Review Render application logs and resolve Django errors. This project's `LOGGING` setting sends Django request exceptions to the service log without enabling `DEBUG`. Run `python manage.py check --deploy` with production settings when possible; review any warnings rather than blindly ignoring them.
5. Remember that migrations preserve schema, not records. Render's local filesystem is not durable storage for user-uploaded media; use persistent/object storage for files that must survive redeploys.

## Quick reference

- **SQLite -> local PostgreSQL:** configure local `DATABASE_URL`, apply migrations, verify in pgAdmin.
- **Local PostgreSQL -> Neon:** apply the same migration files to Neon; transfer data separately if needed.
- **Neon -> Render:** use pooled Neon URL for `DATABASE_URL`, direct URL for `MIGRATIONS_DATABASE_URL`, and set Django's production environment variables in Render.
- **Superuser:** create it against Neon, not a local database, before expecting it to work online.
