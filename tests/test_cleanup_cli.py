import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from empire.store import ScenarioStore

ROOT = Path(__file__).resolve().parents[1]


class DatabaseCleanupCliTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.database = Path(self.directory.name) / "cleanup.sqlite3"
        self.store = ScenarioStore(self.database)
        self.store.create_scenario_idempotent(
            "Cleanup", {"nodes": ["A"], "roads": [], "requests": []}, "cleanup-key-1"
        )
        self.store.record_audit_event("scenario.created", "cleanup-request-1")
        with __import__("sqlite3").connect(self.database) as connection:
            connection.execute(
                "UPDATE idempotency_keys SET expires_at = ?",
                ("2020-01-01T00:00:00Z",),
            )
            connection.execute(
                "UPDATE audit_events SET created_at = ?",
                ("2020-01-01T00:00:00Z",),
            )

    def tearDown(self):
        self.directory.cleanup()

    def run_cleanup(self, *args):
        env = dict(os.environ)
        env["PYTHONPATH"] = str(ROOT)
        return subprocess.run(
            [
                sys.executable,
                str(ROOT / "scripts" / "cleanup_database.py"),
                "--database",
                str(self.database),
                *args,
            ],
            cwd=ROOT,
            env=env,
            text=True,
            capture_output=True,
            check=False,
        )

    def test_default_is_dry_run_and_preserves_records(self):
        result = self.run_cleanup(
            "--purge-expired-keys",
            "--audit-before",
            "2025-01-01T00:00:00Z",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["status"], "dry_run")
        self.assertEqual(report["expired_idempotency_keys_found"], 1)
        self.assertEqual(report["audit_events_before_cutoff_found"], 1)
        self.assertEqual(self.store.count_expired_idempotency_keys(
            datetime(2026, 12, 26, tzinfo=timezone.utc)
        ), 1)
        self.assertEqual(self.store.count_audit_events(), 1)

    def test_execute_removes_only_selected_retention_records(self):
        result = self.run_cleanup(
            "--purge-expired-keys",
            "--audit-before",
            "2025-01-01T00:00:00Z",
            "--execute",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["status"], "executed")
        self.assertEqual(report["idempotency_keys_removed"], 1)
        self.assertEqual(report["audit_events_removed"], 1)
        self.assertEqual(self.store.count_audit_events(), 0)

    def test_naive_audit_cutoff_is_rejected(self):
        result = self.run_cleanup("--audit-before", "2025-01-01T00:00:00")
        self.assertEqual(result.returncode, 2)
        self.assertIn("timezone", result.stderr)

    def test_missing_database_path_is_not_created(self):
        missing = Path(self.directory.name) / "missing" / "typo.sqlite3"
        env = dict(os.environ)
        env["PYTHONPATH"] = str(ROOT)
        result = subprocess.run(
            [
                sys.executable,
                str(ROOT / "scripts" / "cleanup_database.py"),
                "--database",
                str(missing),
                "--purge-expired-keys",
            ],
            cwd=ROOT,
            env=env,
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(result.returncode, 2)
        self.assertFalse(missing.exists())

    def test_no_retention_operation_is_a_usage_error(self):
        result = self.run_cleanup()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("select", result.stderr)


if __name__ == "__main__":
    unittest.main()
