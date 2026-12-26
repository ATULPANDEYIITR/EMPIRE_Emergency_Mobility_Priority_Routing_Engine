import sqlite3
import tempfile
import unittest
from pathlib import Path

from empire.store import IdempotencyConflictError, ScenarioStore

SCENARIO = {"nodes": ["A"], "roads": [], "requests": []}


class IdempotencyStoreTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.path = Path(self.directory.name) / "idempotency.sqlite3"
        self.store = ScenarioStore(self.path)

    def tearDown(self):
        self.directory.cleanup()

    def test_same_key_and_payload_replays_original_record(self):
        first, replayed_first = self.store.create_scenario_idempotent(
            "Retry scenario", SCENARIO, "create-001"
        )
        second, replayed_second = self.store.create_scenario_idempotent(
            "Retry scenario", SCENARIO, "create-001"
        )
        self.assertFalse(replayed_first)
        self.assertTrue(replayed_second)
        self.assertEqual(first, second)
        self.assertEqual(self.store.count_scenarios(), 1)

    def test_same_key_with_different_payload_conflicts(self):
        self.store.create_scenario_idempotent("First", SCENARIO, "create-002")
        with self.assertRaises(IdempotencyConflictError):
            self.store.create_scenario_idempotent(
                "Second", SCENARIO, "create-002"
            )
        self.assertEqual(self.store.count_scenarios(), 1)

    def test_keys_are_validated_and_bounded(self):
        for key in ("", "bad key", "x" * 129):
            with self.subTest(key=key):
                with self.assertRaises(ValueError):
                    self.store.create_scenario_idempotent("Name", SCENARIO, key)

    def test_ttl_is_bounded(self):
        for ttl in (0, 59, 604801, True):
            with self.subTest(ttl=ttl):
                with self.assertRaises(ValueError):
                    self.store.create_scenario_idempotent(
                        "Name", SCENARIO, "ttl-key", ttl_seconds=ttl
                    )

    def test_expired_key_can_be_reused(self):
        first, _ = self.store.create_scenario_idempotent(
            "First", SCENARIO, "expires-001"
        )
        with sqlite3.connect(self.path) as connection:
            connection.execute(
                "UPDATE idempotency_keys SET expires_at = '2000-01-01T00:00:00Z' "
                "WHERE idempotency_key = ?",
                ("expires-001",),
            )
        second, replayed = self.store.create_scenario_idempotent(
            "Second", SCENARIO, "expires-001"
        )
        self.assertFalse(replayed)
        self.assertNotEqual(first["id"], second["id"])
        self.assertEqual(self.store.count_scenarios(), 2)

    def test_create_and_idempotency_record_are_transactional(self):
        with self.assertRaises(ValueError):
            self.store.create_scenario_idempotent(
                "No audit", SCENARIO, "atomic-001", request_id="invalid request"
            )
        self.assertEqual(self.store.count_scenarios(), 0)
        with sqlite3.connect(self.path) as connection:
            self.assertEqual(
                connection.execute("SELECT COUNT(*) FROM idempotency_keys").fetchone()[0],
                0,
            )

    def test_audit_event_is_not_duplicated_on_replay(self):
        _, _ = self.store.create_scenario_idempotent(
            "Audited", SCENARIO, "audit-001", request_id="req-audit-1"
        )
        _, replayed = self.store.create_scenario_idempotent(
            "Audited", SCENARIO, "audit-001", request_id="req-audit-2"
        )
        self.assertTrue(replayed)
        self.assertEqual(self.store.count_audit_events(), 1)


if __name__ == "__main__":
    unittest.main()
