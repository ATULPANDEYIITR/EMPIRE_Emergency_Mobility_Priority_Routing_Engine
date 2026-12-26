# Audit and idempotency retention operations

EMPIRE does not silently delete audit events. Idempotency records expire after 24 hours and are removed opportunistically when another idempotent create is processed. Operators may also inspect and clean records during a controlled maintenance window.

## Preview cleanup

The cleanup command is dry-run by default:

```bash
python scripts/cleanup_database.py \
  --database ./data/empire.sqlite3 \
  --purge-expired-keys \
  --audit-before 2026-01-01T00:00:00Z
```

The report includes the number of expired idempotency keys and audit events older than the selected UTC cutoff. No records are deleted in dry-run mode.

## Execute cleanup

Review the preview and provide the explicit execution flag:

```bash
python scripts/cleanup_database.py \
  --database ./data/empire.sqlite3 \
  --purge-expired-keys \
  --audit-before 2026-01-01T00:00:00Z \
  --execute
```

The audit cutoff must include a timezone. The command normalizes it to UTC. The idempotency registry uses its stored expiry timestamps. Only the selected record classes are removed; scenarios are never deleted by this command.

## Production safeguards

- Take a verified database backup before executing retention cleanup.
- Review the organization's audit and records-retention requirements before deleting operational history.
- Keep a copy of the dry-run JSON report with the approved maintenance record.
- Run the command on the correct database file and verify the path before execution.
- The tool does not perform off-site archival, encryption, legal holds, or automatic retention enforcement.

The audit table is not tamper-evident. For multi-user or regulated operations, move audit history to a centrally managed, access-controlled log service before treating it as an organizational control.
