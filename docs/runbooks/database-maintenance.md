# Database maintenance runbook

This runbook applies to the local SQLite deployment. It does not replace an organization's approved backup, recovery, or records-retention policy.

## Check integrity

Run from the repository root:

```bash
python scripts/check_database.py --database ./data/empire.sqlite3
```

For Docker Compose, use the same file path from inside the container:

```bash
docker compose exec empire python /app/scripts/check_database.py --database /data/empire.sqlite3
```

The report contains an integrity status, SQLite schema version, page count, and freelist count. A non-zero exit status indicates an error. Never use a successful integrity check as proof that scenario semantics or road data are operationally correct.

## Create a backup

A backup uses SQLite's online backup API, which can copy a consistent view while the source database is active:

```bash
python scripts/backup_database.py --source ./data/empire.sqlite3 --destination ./backups/empire-$(date +%Y%m%d-%H%M%S).sqlite3
```

The destination is not overwritten unless `--overwrite` is supplied. The resulting backup is checked for SQLite integrity before it is installed at the requested destination.

For a backup from Docker, copy the data file through a controlled host-side process or use the documented stopped-service copy workflow. Restrict access to the backup directory.

## Restore

1. Stop the application.
2. Preserve the current database as a separate recovery copy.
3. Replace the database file with a verified backup.
4. Start the application and inspect the readiness endpoint.
5. Verify the expected scenario count and open a representative synthetic scenario.
6. Record the restore event under the organization's change-control process.

Do not overwrite an existing database until a second recovery copy exists.

## WAL checkpoint

SQLite write-ahead logging can leave committed transactions in the WAL sidecar until checkpointed. Use a controlled maintenance window and the SQLite checkpoint API when a checkpoint is required. Do not delete `-wal` or `-shm` files manually while the database is open.

## Known limitations

The application does not schedule automatic backups, encrypt backup files, upload backups to off-site storage, verify restore objectives, or enforce retention. Operators must provide those controls at the host or platform layer.
