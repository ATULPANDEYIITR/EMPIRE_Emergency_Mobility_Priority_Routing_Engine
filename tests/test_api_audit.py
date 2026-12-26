import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from empire.api import create_app
from empire.config import AppSettings

TOKEN = "audit-integration-token-" + ("x" * 32)
SCENARIO = {
    "nodes": ["Origin", "Destination"],
    "roads": [
        {"id": "R-1", "source": "Origin", "target": "Destination", "travel_time_minutes": 4}
    ],
    "requests": [
        {
            "id": "AMB-1",
            "origin": "Origin",
            "destination": "Destination",
            "vehicle_type": "ambulance",
            "emergency_level": 5,
        }
    ],
}


class AuditAPITests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        settings = AppSettings(
            database_path=Path(self.directory.name) / "audit-api.sqlite3",
            api_token=TOKEN,
            allowed_hosts=("testserver",),
        )
        self.client = TestClient(create_app(settings=settings))
        self.auth = {"Authorization": f"Bearer {TOKEN}"}

    def tearDown(self):
        self.client.close()
        self.directory.cleanup()

    def test_full_scenario_lifecycle_is_audited(self):
        created = self.client.post(
            "/api/v1/scenarios",
            headers=self.auth,
            json={"name": "Audit scenario", "scenario": SCENARIO},
        )
        self.assertEqual(created.status_code, 201, created.text)
        scenario_id = created.json()["id"]

        updated = self.client.put(
            f"/api/v1/scenarios/{scenario_id}",
            headers=self.auth,
            json={"name": "Audit scenario updated", "scenario": SCENARIO},
        )
        self.assertEqual(updated.status_code, 200, updated.text)

        planned = self.client.post(
            f"/api/v1/scenarios/{scenario_id}/plan",
            headers=self.auth,
        )
        self.assertEqual(planned.status_code, 200, planned.text)

        deleted = self.client.delete(
            f"/api/v1/scenarios/{scenario_id}",
            headers=self.auth,
        )
        self.assertEqual(deleted.status_code, 204)

        history = self.client.get("/api/v1/audit?limit=20", headers=self.auth)
        self.assertEqual(history.status_code, 200)
        self.assertEqual(history.json()["count"], 4)
        event_types = {item["event_type"] for item in history.json()["items"]}
        self.assertEqual(
            event_types,
            {
                "scenario.created",
                "scenario.updated",
                "route.planned",
                "scenario.deleted",
            },
        )
        route_event = next(
            item for item in history.json()["items"] if item["event_type"] == "route.planned"
        )
        self.assertEqual(route_event["scenario_id"], scenario_id)
        self.assertEqual(route_event["metadata"]["planned_count"], 1)
        self.assertNotIn("roads", route_event["metadata"])

    def test_audit_history_is_protected_by_bearer_token(self):
        response = self.client.get("/api/v1/audit")
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json()["error"]["code"], "unauthorized")

    def test_audit_history_can_be_filtered_by_scenario(self):
        created = self.client.post(
            "/api/v1/scenarios",
            headers=self.auth,
            json={"name": "Filter me", "scenario": SCENARIO},
        )
        scenario_id = created.json()["id"]
        other = self.client.get(
            "/api/v1/audit?scenario_id=missing", headers=self.auth
        )
        filtered = self.client.get(
            f"/api/v1/audit?scenario_id={scenario_id}", headers=self.auth
        )
        self.assertEqual(other.json()["count"], 0)
        self.assertEqual(filtered.json()["count"], 1)
        self.assertEqual(filtered.json()["items"][0]["scenario_id"], scenario_id)

    def test_audit_pagination_is_bounded(self):
        response = self.client.get("/api/v1/audit?limit=101", headers=self.auth)
        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.json()["error"]["code"], "validation_failed")


if __name__ == "__main__":
    unittest.main()
