import sqlite3
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from empire.store import ScenarioStore


class RetentionTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.path = Path(self.directory.name) / "retention.sqlite3"
        self.store = ScenarioStore(self.path)

    def tearDown(self):
        self.directory.cleanup()

    def test_expired_idempotency_keys_can_be_counted_and_purged(self):
        self.store.create_scenario_idempotent("One", {"nodes": ["A"], "roads": [], "requests": []}, "retention-1")
        with sqlite3.connect(self.path) as connection:
            connection.execute(
                "UPDATE idempotency_keys SET expires_at = ? WHERE idempotency_key = ?",
                ("2020-01-01T00:00:00Z", "retention-1"),
            )
        now = datetime(2026, 12, 26, tzinfo=timezone.utc)
        self.assertEqual(self.store.count_expired_idempotency_keys(now), 1)
        self.assertEqual(self.store.purge_expired_idempotency_keys(now), 1)
        self.assertEqual(self.store.count_expired_idempotency_keys(now), 0)
        self.assertEqual(self.store.count_scenarios(), 1)

    def test_audit_retention_purge_removes_only_events_before_cutoff(self):
        self.store.record_audit_event("scenario.created", "req-old-1")
        self.store.record_audit_event("scenario.updated", "req-new-1")
        with sqlite3.connect(self.path) as connection:
            connection.execute(
                "UPDATE audit_events SET created_at = ? WHERE request_id = ?",
                ("2020-01-01T00:00:00Z", "req-old-1"),
            )
        cutoff = datetime(2025, 1, 1, tzinfo=timezone.utc)
        self.assertEqual(self.store.count_audit_events_before(cutoff), 1)
        self.assertEqual(self.store.purge_audit_events_before(cutoff), 1)
        self.assertEqual(self.store.count_audit_events(), 1)
        self.assertEqual(
            self.store.list_audit_events()[0]["request_id"],
            "req-new-1",
        )

    def test_retention_requires_timezone_aware_datetimes(self):
        with self.assertRaisesRegex(ValueError, "timezone-aware"):
            self.store.count_audit_events_before(datetime(2025, 1, 1))
        with self.assertRaisesRegex(ValueError, "timezone-aware"):
            self.store.purge_expired_idempotency_keys(datetime(2025, 1, 1))


if __name__ == "__main__":
    unittest.main()
