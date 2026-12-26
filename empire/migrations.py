"""Ordered SQLite schema migrations for EMPIRE."""

from __future__ import annotations

import sqlite3
from collections.abc import Callable

CURRENT_SCHEMA_VERSION = 4


def _migration_1(connection: sqlite3.Connection) -> None:
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS scenarios (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            scenario_json TEXT NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
        """
    )
    connection.execute(
        "CREATE INDEX IF NOT EXISTS idx_scenarios_updated_at "
        "ON scenarios(updated_at DESC, id)"
    )


def _migration_4(connection: sqlite3.Connection) -> None:
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS idempotency_keys (
            scope TEXT NOT NULL,
            idempotency_key TEXT NOT NULL,
            request_sha256 TEXT NOT NULL,
            response_json TEXT NOT NULL,
            created_at TEXT NOT NULL,
            expires_at TEXT NOT NULL,
            PRIMARY KEY (scope, idempotency_key)
        )
        """
    )
    connection.execute(
        "CREATE INDEX IF NOT EXISTS idx_idempotency_keys_expires_at "
        "ON idempotency_keys(expires_at)"
    )


def _migration_3(connection: sqlite3.Connection) -> None:
    columns = {
        row[1] for row in connection.execute("PRAGMA table_info(scenarios)").fetchall()
    }
    if "revision" not in columns:
        connection.execute(
            "ALTER TABLE scenarios ADD COLUMN revision INTEGER NOT NULL DEFAULT 1"
        )


def _migration_2(connection: sqlite3.Connection) -> None:
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS audit_events (
            id TEXT PRIMARY KEY,
            created_at TEXT NOT NULL,
            request_id TEXT NOT NULL,
            event_type TEXT NOT NULL,
            scenario_id TEXT,
            outcome TEXT NOT NULL,
            metadata_json TEXT NOT NULL
        )
        """
    )
    connection.execute(
        "CREATE INDEX IF NOT EXISTS idx_audit_events_created_at "
        "ON audit_events(created_at DESC, id)"
    )
    connection.execute(
        "CREATE INDEX IF NOT EXISTS idx_audit_events_scenario_id "
        "ON audit_events(scenario_id, created_at DESC)"
    )


MIGRATIONS: dict[int, Callable[[sqlite3.Connection], None]] = {
    1: _migration_1,
    2: _migration_2,
    3: _migration_3,
    4: _migration_4,
}


def apply_migrations(connection: sqlite3.Connection) -> int:
    """Apply every pending migration atomically and return the final version."""
    if connection.in_transaction:
        raise RuntimeError("schema migrations require a connection outside a transaction")
    connection.execute("BEGIN EXCLUSIVE")
    try:
        current = int(connection.execute("PRAGMA user_version").fetchone()[0])
        if current > CURRENT_SCHEMA_VERSION:
            raise RuntimeError(
                f"database schema version {current} is newer than supported "
                f"version {CURRENT_SCHEMA_VERSION}"
            )
        for version in sorted(MIGRATIONS):
            if version <= current:
                continue
            MIGRATIONS[version](connection)
            connection.execute(f"PRAGMA user_version = {version}")
        final_version = int(connection.execute("PRAGMA user_version").fetchone()[0])
        connection.commit()
        return final_version
    except Exception:
        connection.rollback()
        raise
