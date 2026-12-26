"""SQLite integrity, checkpoint, and online backup helpers."""

from __future__ import annotations

import os
import sqlite3
from pathlib import Path
from typing import Any

CHECKPOINT_MODES = frozenset({"PASSIVE", "FULL", "RESTART", "TRUNCATE"})


def _integrity_check(connection: sqlite3.Connection) -> list[str]:
    return [str(row[0]) for row in connection.execute("PRAGMA integrity_check").fetchall()]


def check_database(database_path: str | Path) -> dict[str, Any]:
    """Run SQLite integrity check and return bounded operational metadata."""
    path = Path(database_path)
    if not path.is_file():
        raise FileNotFoundError(f"database file does not exist: {path}")
    connection = sqlite3.connect(path, timeout=5.0)
    try:
        results = _integrity_check(connection)
        if results != ["ok"]:
            raise sqlite3.DatabaseError("; ".join(results[:10]))
        return {
            "integrity": "ok",
            "schema_version": int(connection.execute("PRAGMA user_version").fetchone()[0]),
            "page_count": int(connection.execute("PRAGMA page_count").fetchone()[0]),
            "freelist_count": int(connection.execute("PRAGMA freelist_count").fetchone()[0]),
        }
    finally:
        connection.close()


def checkpoint_database(database_path: str | Path, mode: str = "PASSIVE") -> dict[str, int | str]:
    """Checkpoint the WAL using one of SQLite's documented checkpoint modes."""
    normalized = mode.upper()
    if normalized not in CHECKPOINT_MODES:
        raise ValueError(f"checkpoint mode must be one of: {', '.join(sorted(CHECKPOINT_MODES))}")
    path = Path(database_path)
    if not path.is_file():
        raise FileNotFoundError(f"database file does not exist: {path}")
    connection = sqlite3.connect(path, timeout=5.0)
    try:
        row = connection.execute(f"PRAGMA wal_checkpoint({normalized})").fetchone()
        return {
            "mode": normalized,
            "busy": int(row[0]),
            "log_frames": int(row[1]),
            "checkpointed_frames": int(row[2]),
        }
    finally:
        connection.close()


def backup_database(
    source_path: str | Path,
    destination_path: str | Path,
    *,
    overwrite: bool = False,
) -> dict[str, Any]:
    """Create a transactionally consistent SQLite backup through the backup API."""
    source = Path(source_path).resolve()
    destination = Path(destination_path).expanduser().resolve()
    if source == destination:
        raise ValueError("backup destination must differ from source database")
    if not source.is_file():
        raise FileNotFoundError(f"source database does not exist: {source}")
    if destination.exists() and not overwrite:
        raise FileExistsError(f"backup destination already exists: {destination}")

    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_name(destination.name + ".tmp")
    if temporary.exists():
        temporary.unlink()
    source_connection = sqlite3.connect(source, timeout=10.0)
    destination_connection = sqlite3.connect(temporary, timeout=10.0)
    try:
        source_connection.backup(destination_connection, pages=256, sleep=0.05)
        destination_connection.commit()
        integrity = _integrity_check(destination_connection)
        if integrity != ["ok"]:
            raise sqlite3.DatabaseError("; ".join(integrity[:10]))
    except Exception:
        destination_connection.close()
        source_connection.close()
        temporary.unlink(missing_ok=True)
        raise
    else:
        destination_connection.close()
        source_connection.close()

    if os.name == "posix":
        os.chmod(temporary, 0o600)
    os.replace(temporary, destination)
    metadata = check_database(destination)
    return {
        "source": str(source),
        "destination": str(destination),
        "backup_bytes": destination.stat().st_size,
        **metadata,
    }
