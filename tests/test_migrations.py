import sqlite3
import tempfile
import unittest
from pathlib import Path

from empire.migrations import CURRENT_SCHEMA_VERSION, apply_migrations
from empire.store import ScenarioStore


class MigrationTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.database = Path(self.directory.name) / "migration.sqlite3"

    def tearDown(self):
        self.directory.cleanup()

    def connect(self):
        return sqlite3.connect(self.database)

    def test_fresh_database_reaches_current_schema(self):
        connection = self.connect()
        try:
            self.assertEqual(apply_migrations(connection), CURRENT_SCHEMA_VERSION)
            tables = {
                row[0]
                for row in connection.execute(
                    "SELECT name FROM sqlite_master WHERE type = 'table'"
                )
            }
            self.assertIn("scenarios", tables)
            self.assertIn("audit_events", tables)
            self.assertIn("idempotency_keys", tables)
            indexes = {
                row[0]
                for row in connection.execute(
                    "SELECT name FROM sqlite_master WHERE type = 'index'"
                )
            }
            self.assertIn("idx_idempotency_keys_expires_at", indexes)
            self.assertEqual(connection.execute("PRAGMA user_version").fetchone()[0], 4)
        finally:
            connection.close()

    def test_scenario_revision_column_is_added_with_initial_value(self):
        connection = self.connect()
        connection.execute(
            """
            CREATE TABLE scenarios (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                scenario_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        connection.execute(
            "INSERT INTO scenarios VALUES (?, ?, ?, ?, ?)",
            ("legacy", "Legacy", "{}", "2026-01-01T00:00:00Z", "2026-01-01T00:00:00Z"),
        )
        connection.commit()
        self.assertEqual(apply_migrations(connection), 4)
        revision = connection.execute(
            "SELECT revision FROM scenarios WHERE id = 'legacy'"
        ).fetchone()[0]
        self.assertEqual(revision, 1)
        connection.close()

    def test_legacy_scenario_table_is_preserved_and_upgraded(self):
        connection = self.connect()
        connection.execute(
            """
            CREATE TABLE scenarios (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                scenario_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        connection.execute(
            "INSERT INTO scenarios VALUES (?, ?, ?, ?, ?)",
            ("legacy-id", "Legacy", "{}", "2026-01-01T00:00:00Z", "2026-01-01T00:00:00Z"),
        )
        connection.commit()
        self.assertEqual(apply_migrations(connection), 4)
        self.assertEqual(
            connection.execute("SELECT name FROM scenarios WHERE id = 'legacy-id'").fetchone()[0],
            "Legacy",
        )
        connection.close()

    def test_newer_database_version_fails_closed(self):
        connection = self.connect()
        connection.execute("PRAGMA user_version = 999")
        connection.commit()
        with self.assertRaisesRegex(RuntimeError, "newer than supported"):
            apply_migrations(connection)
        self.assertEqual(connection.execute("PRAGMA user_version").fetchone()[0], 999)
        connection.close()

    def test_reapplying_migrations_is_idempotent(self):
        with self.connect() as connection:
            self.assertEqual(apply_migrations(connection), 4)
            self.assertEqual(apply_migrations(connection), 2)
            self.assertEqual(
                connection.execute("SELECT COUNT(*) FROM sqlite_master WHERE name = 'audit_events'").fetchone()[0],
                1,
            )

    def test_store_initialization_applies_migrations(self):
        store = ScenarioStore(self.database)
        self.assertTrue(store.ping())
        with sqlite3.connect(self.database) as connection:
            self.assertEqual(connection.execute("PRAGMA user_version").fetchone()[0], 4)


if __name__ == "__main__":
    unittest.main()
