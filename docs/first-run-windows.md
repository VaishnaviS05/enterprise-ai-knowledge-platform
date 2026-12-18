# First run on Windows

This guide is for running the app on one Windows computer. Docker, AWS, S3, and
Kubernetes are not needed. Keep this development environment private and use
test documents rather than confidential company files.

## What runs

- **PostgreSQL** stores accounts and document data.
- **FastAPI** is the backend API at `http://127.0.0.1:8000`.
- **React with Vite** is the website at `http://localhost:5173`.

The browser uses the Vite development proxy to call the API. Keep both
development terminals open while using the app.

## 1. Install and start PostgreSQL

Install PostgreSQL 16 or newer for Windows if it is not already installed.
During setup, remember the PostgreSQL role password. Use pgAdmin or SQL Shell
(psql) to manage the server and its databases.

For this checkout, the backend is already configured for the local
`enterprise_ai` database and the `postgres` role. In pgAdmin, this is the
database under **Servers → PostgreSQL → Databases → enterprise_ai**. Do not
create a second `knowledge` database just because that name appears in the
generic `.env.example` or Docker Compose defaults.

If you are setting up a separate development database from scratch, you can
instead create a dedicated role and database in pgAdmin's Query Tool, connected
to the built-in `postgres` database:

```sql
CREATE USER knowledge_app WITH PASSWORD 'replace-with-a-local-development-password';
CREATE DATABASE knowledge OWNER knowledge_app;
```

For that separate setup, use `knowledge` and `knowledge_app` in the backend
configuration below. Replace the example password with a private local value.
Do not reuse a production password or commit it to source control.

Check that PostgreSQL is accepting connections:

```powershell
psql -h localhost -p 5432 -U postgres -d enterprise_ai -c "SELECT 1;"
```

If `psql` is not on `PATH`, run it from the PostgreSQL `bin` folder or use
pgAdmin to confirm you can connect to the `enterprise_ai` database. The
password requested by PostgreSQL is the password for the PostgreSQL `postgres`
role, not your website account password.

## 2. Configure the backend

The backend's existing `backend/.env` is local configuration and must remain
private. From the repository root, open it in VS Code:

```powershell
code .\backend\.env
```

These values match the existing local database for this checkout. `DATABASE_PASSWORD`
must be the password for the PostgreSQL `postgres` role on your computer. Keep
the other required settings in that file:

```dotenv
DATABASE_HOST=localhost
DATABASE_PORT=5432
DATABASE_NAME=enterprise_ai
DATABASE_USER=postgres
DATABASE_PASSWORD=your-postgresql-postgres-role-password
SECRET_KEY=replace-with-a-random-secret-at-least-32-characters
AI_ENABLED=false
```

Generate a random local secret from PowerShell:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Paste the result as `SECRET_KEY`. Do not paste passwords or API keys into chat,
screenshots, source files, or Git commits. The root `.env.example` is a
reference template; the backend reads `.env` from the directory in which its
commands are run, so use `backend/.env` for this guide.

## 3. Install backend packages and create the database tables

Run these commands from a new PowerShell terminal:

```powershell
Set-Location 'D:\Enterprise AI Knowledge Management Platform\backend'
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m alembic upgrade head
```

If `backend/.venv` does not exist, create it first:

```powershell
Set-Location 'D:\Enterprise AI Knowledge Management Platform\backend'
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m alembic upgrade head
```

The migration command creates or updates the application's tables in the
configured database. Make sure `backend/.env` points to your local development
database, not a shared or production database. This checkout adds a migration
to allow CSV and XLSX documents. Run `alembic upgrade head` before starting the
updated application; it updates the existing schema without deleting document
data.

## 4. Start the backend

In the same backend terminal, start FastAPI:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

Leave that terminal running. Check these addresses in a browser:

- API status: `http://127.0.0.1:8000/health/live`
- Database readiness: `http://127.0.0.1:8000/health/ready`
- Interactive API documentation: `http://127.0.0.1:8000/docs`

## 5. Start the frontend

Open a second PowerShell terminal:

```powershell
Set-Location 'D:\Enterprise AI Knowledge Management Platform\frontend'
npm ci
npm run dev
```

Open the address Vite prints, normally `http://localhost:5173`. Register an
account and sign in. New accounts are employees and can access their own
documents. Supported uploads are PDF, DOCX, TXT, CSV, and XLSX (up to 10 MB).
In this local Windows setup, document extraction runs in the API process, so
you do not need Redis or a separate worker. XLSX formulas are not calculated;
cached values saved in the workbook are extracted.

For scanned PDF pages, install Tesseract OCR and make sure `tesseract.exe` is
available on `PATH`. Text-based PDFs, DOCX, and TXT do not need OCR.

## 6. Create the first local administrator

The public registration endpoint intentionally creates employee accounts; it
does not allow a visitor to choose the administrator role. After registering
and signing in once, stop the backend (Ctrl+C), then in a backend terminal run:

```powershell
Set-Location 'D:\Enterprise AI Knowledge Management Platform\backend'
.\.venv\Scripts\python.exe -m app.cli promote-admin you@example.com
```

Replace the email with the exact address you registered. The command asks for
confirmation, checks that the account exists and is active, and only then
promotes it. Start the backend again. Sign out and sign back in for the new
administrator role to take effect. Use this only against your local
development database.

## 7. Optional: enable AI features

AI chat, document summaries, and vector indexing require a working
OpenAI-compatible API key and network access to that provider. AI is disabled
by default. Do not enable it for company documents until your organization
approves the provider and data handling.

In `backend/.env`, set:

```dotenv
AI_ENABLED=true
OPENAI_API_KEY=your-provider-key
OPENAI_BASE_URL=https://api.openai.com/v1
EMBEDDING_MODEL=text-embedding-3-small
LLM_MODEL=gpt-4o-mini
CHROMA_PERSIST_DIRECTORY=.chroma
```

Keep the key only in the private local `.env`, never in Git. Restart the
backend after changing settings. ChromaDB runs locally in persistent mode when
`CHROMA_HOST` is unset; it does not require Docker for a local development
run. Confirm the settings at `http://127.0.0.1:8000/health/features`, upload a
test document, and check its embedding status before trying chat or summaries.
Provider billing, model availability, and live API behavior depend on your
provider account and cannot be verified without its credentials.

## 8. Run tests

Backend unit tests (run from `backend`):

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Frontend tests and production build (run from `frontend`):

```powershell
npm test
npm run build
```

Browser end-to-end tests use Playwright and its Chromium browser:

```powershell
npx playwright install chromium
npm run test:e2e
```

The PostgreSQL document-workflow integration tests are opt-in. First confirm
the backend is configured to use your disposable local development database
and migrations have run, then:

```powershell
$env:RUN_POSTGRES_INTEGRATION_TESTS = "1"
.\.venv\Scripts\python.exe -m unittest tests.test_document_workflow_integration -v
Remove-Item Env:\RUN_POSTGRES_INTEGRATION_TESTS
```

## Optional: Docker Desktop and background processing

Docker is not needed for the local setup above. Choose this option if you want
to run the complete container stack, including the Redis queue and background
worker.

1. Install Docker Desktop for Windows using [Docker's official installation
   guide](https://docs.docker.com/desktop/setup/install/windows-install/).
   Choose the WSL 2 backend when offered. Windows may ask you to enable WSL 2
   or restart; follow the installer prompts, and do not continue until Docker
   Desktop says its engine is running.
2. Open a new PowerShell window and verify the tools are available:

   ```powershell
   docker --version
   docker compose version
   ```

3. In the repository root, copy `.env.example` to `.env`. Edit `.env` and
   replace `POSTGRES_PASSWORD` and `SECRET_KEY` with private random values.
   Keep this file local; never commit it. The Compose database is separate
   from your Windows PostgreSQL server: it uses the `knowledge` database
   inside its container and publishes port `5433` by default, leaving your
   existing local server on port `5432` alone.
4. Start the stack from the repository root:

   ```powershell
   docker compose config
   docker compose up --build
   ```

   Wait for the services to become healthy. Open the website at
   `http://localhost:8080` and the API documentation at
   `http://localhost:8000/docs`. In this setup uploads are queued through
   Redis and extracted by the worker; the website updates the processing
   status automatically.
5. To stop the stack, press Ctrl+C in the terminal. To start it again later,
   run `docker compose up` from the repository root. The named database and
   upload volumes persist between starts. Do not use `docker compose down -v`
   unless you deliberately want to delete that container data.

Email status messages are optional and disabled by default. To turn them on
for the Compose stack, configure `EMAIL_ENABLED=true`, `SMTP_HOST`, and
`SMTP_FROM_EMAIL` in the root `.env`; add `SMTP_USERNAME` and `SMTP_PASSWORD`
together if your provider requires authentication. SMTP failures are logged
by the worker, while in-app notifications remain available.

## Common problems

| What you see | Check |
| --- | --- |
| `password authentication failed` | `DATABASE_USER` and `DATABASE_PASSWORD` in `backend/.env` must match PostgreSQL. |
| `connection refused` on port 5432 | Start the PostgreSQL Windows service and confirm its configured port. |
| Docker says port 5432 is already in use | Keep your local PostgreSQL on 5432 and confirm root `.env` has `POSTGRES_PORT=5433`. |
| Docker command cannot connect to its engine | Start Docker Desktop and wait until it reports the engine is running. |
| Backend says a required setting is missing | Run backend commands from the `backend` directory and verify `backend/.env` exists. |
| Browser cannot connect to API | Keep the backend running on port 8000 and use the Vite URL from `npm run dev`. |
| Scanned pages contain no text | Install Tesseract, make it available on `PATH`, and try a clearer scan. |
| AI returns a configuration error | Keep AI disabled, or confirm provider approval, key, model names, and API access in `backend/.env`. |
