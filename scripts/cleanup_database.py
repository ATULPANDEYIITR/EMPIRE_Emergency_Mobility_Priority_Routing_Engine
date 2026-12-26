"""Preview or execute local SQLite retention cleanup."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from datetime import datetime, timezone

from empire.store import ScenarioStore


def _parse_utc(value: str) -> datetime:
    normalized = value[:-1] + "+00:00" if value.endswith("Z") else value
    parsed = datetime.fromisoformat(normalized)
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("audit cutoff must include a timezone, such as Z or +00:00")
    return parsed.astimezone(timezone.utc)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Preview or execute EMPIRE audit and idempotency retention cleanup."
    )
    parser.add_argument(
        "--database",
        default=os.getenv("EMPIRE_DB_PATH", "./data/empire.sqlite3"),
        help="SQLite database path.",
    )
    parser.add_argument(
        "--purge-expired-keys",
        action="store_true",
        help="Include expired idempotency keys in the cleanup.",
    )
    parser.add_argument(
        "--audit-before",
        help="Include audit events older than this timezone-aware ISO timestamp.",
    )
    parser.add_argument(
        "--execute",
        action="store_true",
        help="Perform the deletions. Without this flag the command is dry-run only.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not args.purge_expired_keys and args.audit_before is None:
        parser.error("select --purge-expired-keys and/or --audit-before")

    try:
        cutoff = _parse_utc(args.audit_before) if args.audit_before else None
        if not Path(args.database).is_file():
            raise FileNotFoundError(f"database file does not exist: {args.database}")
        store = ScenarioStore(args.database)
        now = datetime.now(timezone.utc)
        expired_count = (
            store.count_expired_idempotency_keys(now) if args.purge_expired_keys else 0
        )
        audit_count = (
            store.count_audit_events_before(cutoff) if cutoff is not None else 0
        )
        removed_keys = removed_events = 0
        if args.execute:
            if args.purge_expired_keys:
                removed_keys = store.purge_expired_idempotency_keys(now)
            if cutoff is not None:
                removed_events = store.purge_audit_events_before(cutoff)
    except (OSError, ValueError, RuntimeError) as exc:
        print(json.dumps({"status": "error", "message": str(exc)}), file=sys.stderr)
        return 2

    report = {
        "status": "executed" if args.execute else "dry_run",
        "expired_idempotency_keys_found": expired_count,
        "audit_events_before_cutoff_found": audit_count,
        "idempotency_keys_removed": removed_keys,
        "audit_events_removed": removed_events,
        "audit_cutoff_utc": cutoff.isoformat() if cutoff is not None else None,
    }
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
