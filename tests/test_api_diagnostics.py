import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from empire.api import create_app
from empire.config import AppSettings

TOKEN = "diagnostics-api-token-" + ("x" * 32)


class DiagnosticsAPITests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        settings = AppSettings(
            database_path=Path(self.directory.name) / "diagnostics.sqlite3",
            api_token=TOKEN,
            allowed_hosts=("testserver",),
        )
        self.client = TestClient(create_app(settings=settings))
        self.headers = {"Authorization": f"Bearer {TOKEN}"}

    def tearDown(self):
        self.client.close()
        self.directory.cleanup()

    def test_diagnostics_reports_structure_and_safety_flags(self):
        scenario = {
            "nodes": ["A", "B", "C"],
            "roads": [{"id": "R1", "source": "A", "target": "B", "travel_time_minutes": 2}],
            "requests": [],
        }
        created = self.client.post(
            "/api/v1/scenarios",
            headers=self.headers,
            json={"name": "Disconnected test", "scenario": scenario},
        ).json()
        response = self.client.post(
            f"/api/v1/scenarios/{created['id']}/diagnostics",
            headers=self.headers,
        )
        self.assertEqual(response.status_code, 200, response.text)
        payload = response.json()
        self.assertEqual(payload["network"]["isolated_nodes"], ["C"])
        self.assertEqual(payload["network"]["weakly_connected_components"], [["A", "B"], ["C"]])
        self.assertFalse(payload["live_traffic_used"])
        self.assertFalse(payload["dispatch_executed"])

    def test_diagnostics_records_audit_event(self):
        created = self.client.post(
            "/api/v1/scenarios",
            headers=self.headers,
            json={
                "name": "Audit diagnostics",
                "scenario": {"nodes": ["A"], "roads": [], "requests": []},
            },
        ).json()
        self.client.post(
            f"/api/v1/scenarios/{created['id']}/diagnostics",
            headers=self.headers,
        )
        events = self.client.get(
            f"/api/v1/audit?scenario_id={created['id']}",
            headers=self.headers,
        ).json()
        self.assertIn("scenario.analyzed", {event["event_type"] for event in events["items"]})

    def test_diagnostics_endpoint_requires_authentication(self):
        response = self.client.post("/api/v1/scenarios/not-found/diagnostics")
        self.assertEqual(response.status_code, 401)


if __name__ == "__main__":
    unittest.main()
