"""Check SQLite integrity and print machine-readable database metadata."""

from __future__ import annotations

import argparse
import json
import os
import sys

from empire.maintenance import check_database


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check EMPIRE SQLite database integrity.")
    parser.add_argument(
        "--database",
        default=os.getenv("EMPIRE_DB_PATH", "./data/empire.sqlite3"),
        help="Path to the EMPIRE SQLite database.",
    )
    args = parser.parse_args(argv)
    try:
        result = check_database(args.database)
    except (OSError, ValueError) as exc:
        print(json.dumps({"integrity": "error", "message": str(exc)}), file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
