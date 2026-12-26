# SQLite schema migrations

EMPIRE uses a small ordered migration registry rather than applying table DDL ad hoc during application startup.

## Current schema

The schema version is stored in SQLite `PRAGMA user_version`.

| Version | Change |
|---:|---|
| 1 | Create the scenarios table and update-time index |
| 2 | Create the append-only audit-events table and indexes |
| 3 | Add the scenario revision counter for optimistic concurrency |
| 4 | Add scoped idempotency-key storage and expiry index |

The current schema version is **4**, exposed as `CURRENT_SCHEMA_VERSION` in `empire.migrations`.

## Migration behavior

1. The repository opens a SQLite connection and enables WAL mode.
2. The migration runner starts an exclusive transaction.
3. It reads the current schema version.
4. It applies only migrations with a greater version, in ascending order.
5. It updates `PRAGMA user_version` inside the same transaction.
6. It commits all pending changes together. On any exception it rolls back.
7. If a database was created by a newer EMPIRE release, startup fails closed instead of attempting to downgrade it.

Migration functions must be deterministic and safe to execute on a database version immediately preceding their own version. Existing scenario rows are retained when version 1 is applied to a legacy database that already contains the scenarios table. Migration 3 adds `revision` with a default value of 1 so existing scenarios remain updateable. Migration 4 creates the idempotency registry without changing saved scenario content.

## Adding a migration

- Add a monotonically increasing integer function in `empire/migrations.py`.
- Register it in `MIGRATIONS`.
- Never edit an already released migration.
- Add tests for a fresh database, a representative previous version, repeated startup, failure rollback, and preservation of existing operator data.
- Update this document and the database schema reference.
- Require CI to pass before release.

## Backup and recovery

Back up the SQLite database before upgrading a persistent installation. Stop the service before copying the database file, or use SQLite's online backup API. WAL sidecar files may contain committed data that is not yet in the main file. Restore from a verified backup with the application stopped.

Migrations are transactional, but this does not remove the need for tested backups. A successful schema migration is not evidence that the application's routing behavior is operationally approved.
