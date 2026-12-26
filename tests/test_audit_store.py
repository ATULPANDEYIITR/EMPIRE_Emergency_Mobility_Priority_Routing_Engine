import tempfile
import unittest
from pathlib import Path

from empire.store import ScenarioStore


class AuditStoreTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.store = ScenarioStore(Path(self.directory.name) / "audit.sqlite3")

    def tearDown(self):
        self.directory.cleanup()

    def test_event_is_saved_with_allowlisted_metadata(self):
        event = self.store.record_audit_event(
            "scenario.exported",
            "req-audit-01",
            scenario_id="scenario-1",
            metadata={"name": "Training", "route_count": 3},
        )
        saved = self.store.list_audit_events(limit=10)
        self.assertEqual(len(saved), 1)
        self.assertEqual(saved[0]["id"], event["id"])
        self.assertEqual(saved[0]["metadata"], {"name": "Training", "route_count": 3})

    def test_sensitive_metadata_keys_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "unsupported audit metadata"):
            self.store.record_audit_event(
                "scenario.created",
                "req-audit-02",
                metadata={"authorization": "Bearer secret"},
            )
        self.assertEqual(self.store.count_audit_events(), 0)

    def test_oversized_metadata_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "4 KiB"):
            self.store.record_audit_event(
                "scenario.updated",
                "req-audit-03",
                metadata={"name": "x" * 5000},
            )

    def test_invalid_event_name_and_request_id_are_rejected(self):
        with self.assertRaises(ValueError):
            self.store.record_audit_event("Invalid Event", "req-audit-04")
        with self.assertRaises(ValueError):
            self.store.record_audit_event("scenario.created", "bad request id")

    def test_invalid_outcome_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "outcome"):
            self.store.record_audit_event(
                "scenario.updated", "req-audit-05", outcome="maybe"
            )

    def test_scenario_and_audit_event_commit_together(self):
        created = self.store.create_scenario(
            "Audited scenario",
            {"nodes": ["A"], "roads": [], "requests": []},
            request_id="req-create-1",
        )
        events = self.store.list_audit_events()
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["event_type"], "scenario.created")
        self.assertEqual(events[0]["scenario_id"], created["id"])

    def test_audit_failure_rolls_back_scenario_insert(self):
        with self.assertRaises(ValueError):
            self.store.create_scenario(
                "Should roll back",
                {"nodes": ["A"], "roads": [], "requests": []},
                request_id="invalid request id",
            )
        self.assertEqual(self.store.count_scenarios(), 0)
        self.assertEqual(self.store.count_audit_events(), 0)

    def test_audit_listing_can_filter_by_scenario(self):
        self.store.record_audit_event(
            "scenario.created", "req-audit-06", scenario_id="scenario-a"
        )
        self.store.record_audit_event(
            "scenario.deleted", "req-audit-07", scenario_id="scenario-b"
        )
        filtered = self.store.list_audit_events(scenario_id="scenario-a")
        self.assertEqual(len(filtered), 1)
        self.assertEqual(filtered[0]["scenario_id"], "scenario-a")


if __name__ == "__main__":
    unittest.main()
