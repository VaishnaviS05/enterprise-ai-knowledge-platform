# Contributing

## Branch and pull-request workflow

- Keep `main` deployable; do not commit directly to it.
- Create short-lived branches from an up-to-date `main`:
  - `feature/<phase>-<short-description>`
  - `fix/<short-description>`
  - `docs/<short-description>`
- Keep changes focused and use descriptive commit messages.
- Open a pull request to `main`, explain the user-visible and database changes,
  and link related issues.
- Resolve review feedback and wait for both required checks to pass before
  merging.
- Delete the feature branch after merge.

Repository maintainers should configure a GitHub branch rule for `main`:

1. Require a pull request before merging and at least one approval.
2. Require approval of the most recent reviewable push.
3. Require status checks `Backend checks` and `Frontend build`.
4. Require branches to be up to date before merging.
5. Block force pushes and branch deletion.
6. Require conversation resolution and dismiss stale approvals after new
   commits.

These settings are repository-host controls and cannot be enforced by files
inside this checkout. Configure them under **Settings → Rules → Rulesets** (or
**Settings → Branches** on repositories using classic branch protection).

## Local verification

Run backend tests and migration checks from `backend`:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m compileall -q app alembic tests
.\.venv\Scripts\alembic.exe upgrade head --sql
.\.venv\Scripts\alembic.exe downgrade b6c09f8d2a41:72d9c4a103ef --sql
.\.venv\Scripts\alembic.exe check
```

Run the frontend production build from `frontend`:

```powershell
npm ci
npm test
npx playwright install chromium
npm run test:e2e
npm run build
```

If a change needs PostgreSQL, apply migrations to a development/test database
and add a focused integration test. Never test destructive migrations against
production data.

## Database changes

- Update SQLAlchemy models and add a forward Alembic migration.
- Review generated SQL and include explicit constraint/index names.
- Ensure migrations preserve existing data or include a safe data migration.
- Verify upgrade and downgrade behavior on a disposable database.
- Do not edit an already-applied migration; create a new revision instead.
- Update the database documentation when schema, backup, or restore behavior
  changes.

## Secrets and generated files

- Never commit `.env` files, API keys, passwords, private certificates, uploaded
  documents, database dumps, virtual environments, or build output.
- Use `.env.example` with placeholder values to describe local configuration.
- Inspect `git status` and `git diff --check` before opening a pull request.
- Do not add a local environment or test fixture containing real company data.
