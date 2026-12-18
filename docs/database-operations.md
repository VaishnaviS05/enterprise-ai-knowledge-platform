# PostgreSQL Backup and Restore

This project stores document metadata, extracted text, and chunks in
PostgreSQL. Original uploaded files are stored separately under
`backend/uploads/`; a database dump alone is not a complete document backup.
Back up both the database and upload storage using a coordinated snapshot or a
maintenance window so their contents remain consistent.

## Prerequisites and safeguards

- Install PostgreSQL client tools (`pg_dump`, `pg_restore`, and `createdb`) that
  match the server's major version.
- Use a dedicated database role with only the permissions needed for backup or
  restore.
- Configure credentials through the OS-protected PostgreSQL password file or
  an approved secret manager. Do not put passwords in command arguments,
  scripts, shell history, or source control.
- Store backups in an access-restricted directory, encrypt them at rest and in
  transit, and follow the organization's retention policy.
- Test restores periodically into a separate, disposable database. Do not run
  restore commands against production while following this procedure.

## Create a database backup

In PowerShell, set the connection values for the target database. `pg_dump`
will prompt for a password if the PostgreSQL password file is not configured.

```powershell
$env:PGHOST = "localhost"
$env:PGPORT = "5432"
$env:PGUSER = "enterprise_ai_backup"
$database = "enterprise_ai"
$backupDirectory = Join-Path $env:USERPROFILE "database-backups"
New-Item -ItemType Directory -Force -Path $backupDirectory | Out-Null
$backup = Join-Path $backupDirectory (
    "enterprise_ai_{0}.dump" -f (Get-Date -Format "yyyyMMdd_HHmmss")
)

pg_dump --format=custom --no-owner --no-acl --file="$backup" $database
if ($LASTEXITCODE -ne 0) {
    throw "pg_dump failed with exit code $LASTEXITCODE"
}
Get-FileHash -Algorithm SHA256 $backup
```

Copy the checksum alongside the backup through the approved protected backup
process. Back up `backend/uploads/` with the same retention and access controls.
Keep database dumps and uploaded company documents out of Git.

## Restore into a new verification database

Create a new empty database, then restore the custom-format dump into it.
Replace the example names with the protected backup path and a unique
verification database name.

```powershell
$env:PGHOST = "localhost"
$env:PGPORT = "5432"
$env:PGUSER = "enterprise_ai_restore"
$restoreDatabase = "enterprise_ai_restore_check"
$backup = Join-Path $env:USERPROFILE "database-backups\enterprise_ai_YYYYMMDD_HHMMSS.dump"

createdb --owner="$env:PGUSER" $restoreDatabase
if ($LASTEXITCODE -ne 0) {
    throw "Could not create the empty verification database"
}

pg_restore --exit-on-error --no-owner --no-acl --dbname="$restoreDatabase" "$backup"
if ($LASTEXITCODE -ne 0) {
    throw "pg_restore failed with exit code $LASTEXITCODE"
}
```

If a restore attempt fails, keep the verification database for diagnosis or
drop only that explicitly named disposable database after confirming the
target. Do not use `--clean` against a production database.

Point the application at the restored database using its normal environment
configuration, then verify the Alembic revision and basic table counts:

```powershell
psql --dbname="$restoreDatabase" -c "SELECT version_num FROM alembic_version;"
psql --dbname="$restoreDatabase" -c "SELECT count(*) FROM users;"
psql --dbname="$restoreDatabase" -c "SELECT count(*) FROM documents;"
psql --dbname="$restoreDatabase" -c "SELECT count(*) FROM document_chunks;"
```

Also verify that the corresponding upload files exist and that authenticated
document listing, download, and extracted-text reads work against this restored
environment. Compare counts and outcomes to the backup window; do not print
document text or personal data into routine backup logs.

## Migration and recovery notes

- Apply schema updates with `alembic upgrade head` after taking the required
  pre-deployment backup.
- Review migration SQL before applying it to production.
- Keep backups through the organization's required retention period and
  periodically test both database and upload restoration.
- Define and document service-specific RPO/RTO targets before calling the
  process production-ready.
