import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from empire.api import create_app
from empire.config import AppSettings

SAMPLE = {
    "nodes": ["A", "B", "C"],
    "roads": [
        {"id": "A-B", "source": "A", "target": "B", "travel_time_minutes": 2},
        {"id": "B-C", "source": "B", "target": "C", "travel_time_minutes": 3},
    ],
    "requests": [
        {
            "id": "AMB-01",
            "origin": "A",
            "destination": "C",
            "vehicle_type": "ambulance",
            "emergency_level": 5,
        }
    ],
}


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.database_path = Path(self.directory.name) / "test.sqlite3"
        app = create_app(database_path=self.database_path, api_token=None, allowed_hosts=["localhost", "127.0.0.1", "testserver"])
        self.client = TestClient(app)

    def tearDown(self):
        self.client.close()
        self.directory.cleanup()

    def create_scenario(self):
        response = self.client.post(
            "/api/v1/scenarios",
            json={"name": "Integration scenario", "scenario": SAMPLE},
        )
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()

    def test_health_readiness_and_dashboard(self):
        self.assertEqual(self.client.get("/api/v1/healthz").json()["status"], "ok")
        self.assertEqual(self.client.get("/api/v1/readyz").json()["status"], "ready")
        page = self.client.get("/")
        self.assertEqual(page.status_code, 200)
        self.assertIn("EMPIRE", page.text)
        assets = self.client.get("/static/app.js")
        self.assertEqual(assets.status_code, 200)
        self.assertIn("refreshScenarios", assets.text)
        self.assertEqual(page.headers["x-content-type-options"], "nosniff")
        self.assertIn("no-store", self.client.get("/api/v1/scenarios").headers["cache-control"])

    def test_scenario_create_list_get_update_delete(self):
        created = self.create_scenario()
        scenario_id = created["id"]
        listed = self.client.get("/api/v1/scenarios").json()
        self.assertEqual(listed["count"], 1)
        self.assertEqual(listed["items"][0]["id"], scenario_id)

        loaded = self.client.get(f"/api/v1/scenarios/{scenario_id}")
        self.assertEqual(loaded.status_code, 200)
        self.assertEqual(loaded.json()["scenario"], SAMPLE)

        updated = self.client.put(
            f"/api/v1/scenarios/{scenario_id}",
            json={"name": "Updated", "scenario": {**SAMPLE, "requests": []}},
        )
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(updated.json()["name"], "Updated")
        self.assertEqual(updated.json()["scenario"]["requests"], [])

        deleted = self.client.delete(f"/api/v1/scenarios/{scenario_id}")
        self.assertEqual(deleted.status_code, 204)
        self.assertEqual(self.client.get(f"/api/v1/scenarios/{scenario_id}").status_code, 404)

    def test_scenarios_persist_across_application_instances(self):
        created = self.create_scenario()
        restarted = create_app(database_path=self.database_path, api_token=None, allowed_hosts=["localhost", "127.0.0.1", "testserver"])
        with TestClient(restarted) as client:
            response = client.get(f"/api/v1/scenarios/{created['id']}")
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()["scenario"], SAMPLE)

    def test_plan_endpoint_returns_explicit_safety_flags_and_route(self):
        scenario_id = self.create_scenario()["id"]
        response = self.client.post(f"/api/v1/scenarios/{scenario_id}/plan")
        self.assertEqual(response.status_code, 200, response.text)
        payload = response.json()
        self.assertFalse(payload["live_traffic_used"])
        self.assertFalse(payload["dispatch_executed"])
        self.assertEqual(payload["summary"], {"total": 1, "planned": 1, "unroutable": 0})
        self.assertEqual(payload["plans"][0]["path"], ["A", "B", "C"])
        self.assertEqual(payload["plans"][0]["estimated_travel_time_minutes"], 5.0)

    def test_invalid_scenario_is_rejected_before_persistence(self):
        invalid = {"nodes": ["A", "A"], "roads": [], "requests": []}
        response = self.client.post(
            "/api/v1/scenarios",
            json={"name": "Invalid", "scenario": invalid},
        )
        self.assertEqual(response.status_code, 422)
        self.assertEqual(self.client.get("/api/v1/scenarios").json()["count"], 0)

    def test_unknown_scenario_returns_not_found(self):
        self.assertEqual(self.client.get("/api/v1/scenarios/not-a-uuid").status_code, 404)

    def test_bearer_token_protects_scenario_api(self):
        token = "test-token-" + ("x" * 32)
        protected = create_app(
            database_path=Path(self.directory.name) / "protected.sqlite3",
            api_token=token,
            allowed_hosts=["localhost", "127.0.0.1", "testserver"],
        )
        client = TestClient(protected)
        try:
            self.assertEqual(client.get("/api/v1/healthz").status_code, 200)
            self.assertEqual(client.get("/api/v1/scenarios").status_code, 401)
            allowed = client.get(
                "/api/v1/scenarios",
                headers={"Authorization": f"Bearer {token}"},
            )
            self.assertEqual(allowed.status_code, 200)
        finally:
            client.close()

    def test_app_settings_object_controls_token_and_allowed_hosts(self):
        token = "settings-token-" + ("z" * 40)
        settings = AppSettings.from_env({
            "EMPIRE_DB_PATH": str(self.database_path),
            "EMPIRE_API_TOKEN": token,
            "EMPIRE_ALLOWED_HOSTS": "testserver",
        })
        configured = create_app(settings=settings)
        with TestClient(configured) as client:
            self.assertEqual(client.get("/api/v1/scenarios").status_code, 401)
            allowed = client.get(
                "/api/v1/scenarios",
                headers={"Authorization": f"Bearer {token}"},
            )
            self.assertEqual(allowed.status_code, 200)
            self.assertEqual(client.get("/", headers={"Host": "localhost"}).status_code, 400)

    def test_custom_api_body_limit_is_applied(self):
        settings = AppSettings(
            database_path=self.database_path,
            api_token=None,
            allowed_hosts=("testserver",),
            max_api_body_bytes=1024,
        )
        configured = create_app(settings=settings)
        with TestClient(configured) as client:
            response = client.post(
                "/api/v1/scenarios",
                content=b"x" * 1025,
                headers={"Content-Type": "application/json"},
            )
            self.assertEqual(response.status_code, 413)

    def test_weak_api_token_is_rejected_at_startup(self):
        with self.assertRaises(ValueError):
            create_app(
                database_path=Path(self.directory.name) / "weak.sqlite3",
                api_token="short",
            )

    def test_api_rejects_untrusted_host(self):
        response = self.client.get("/", headers={"Host": "attacker.invalid"})
        self.assertEqual(response.status_code, 400)

    def test_api_rejects_oversized_request_body(self):
        response = self.client.post(
            "/api/v1/scenarios",
            content=b"x" * (6 * 1024 * 1024 + 1),
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(response.status_code, 413)

    def test_route_planning_rejects_an_oversized_optional_body(self):
        scenario_id = self.create_scenario()["id"]
        response = self.client.post(
            f"/api/v1/scenarios/{scenario_id}/plan",
            content=b"x" * (6 * 1024 * 1024 + 1),
            headers={"Content-Type": "application/octet-stream"},
        )
        self.assertEqual(response.status_code, 413)


if __name__ == "__main__":
    unittest.main()
