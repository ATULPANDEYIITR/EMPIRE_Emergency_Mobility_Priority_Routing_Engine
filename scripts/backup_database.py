"""Create a consistent SQLite backup of the EMPIRE database."""

from __future__ import annotations

import argparse
import json
import os
import sys

from empire.maintenance import backup_database


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Create a consistent EMPIRE SQLite backup.")
    parser.add_argument(
        "--source",
        default=os.getenv("EMPIRE_DB_PATH", "./data/empire.sqlite3"),
        help="Source SQLite database path.",
    )
    parser.add_argument("--destination", required=True, help="Backup file path.")
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Replace the destination only when explicitly requested.",
    )
    args = parser.parse_args(argv)
    try:
        result = backup_database(args.source, args.destination, overwrite=args.overwrite)
    except (OSError, ValueError, RuntimeError) as exc:
        print(json.dumps({"backup": "error", "message": str(exc)}), file=sys.stderr)
        return 2
    print(json.dumps({"backup": "success", **result}, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
