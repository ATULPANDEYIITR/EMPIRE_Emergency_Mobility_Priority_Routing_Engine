import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from empire.api import create_app
from empire.config import AppSettings

SCENARIO = {"nodes": ["A"], "roads": [], "requests": []}


class ScenarioRevisionAPITests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        settings = AppSettings(
            database_path=Path(self.directory.name) / "revision-api.sqlite3",
            api_token=None,
            allowed_hosts=("testserver",),
        )
        self.client = TestClient(create_app(settings=settings))

    def tearDown(self):
        self.client.close()
        self.directory.cleanup()

    def test_create_get_update_return_revision_and_etag(self):
        created = self.client.post(
            "/api/v1/scenarios",
            json={"name": "Revision one", "scenario": SCENARIO},
        )
        self.assertEqual(created.status_code, 201)
        self.assertEqual(created.json()["revision"], 1)
        self.assertEqual(created.headers["etag"], '"1"')

        scenario_id = created.json()["id"]
        loaded = self.client.get(f"/api/v1/scenarios/{scenario_id}")
        self.assertEqual(loaded.json()["revision"], 1)
        self.assertEqual(loaded.headers["etag"], '"1"')

        updated = self.client.put(
            f"/api/v1/scenarios/{scenario_id}",
            json={
                "name": "Revision two",
                "scenario": SCENARIO,
                "expected_revision": 1,
            },
        )
        self.assertEqual(updated.status_code, 200, updated.text)
        self.assertEqual(updated.json()["revision"], 2)
        self.assertEqual(updated.headers["etag"], '"2"')

    def test_stale_update_returns_conflict_and_preserves_latest_value(self):
        created = self.client.post(
            "/api/v1/scenarios",
            json={"name": "Original", "scenario": SCENARIO},
        ).json()
        scenario_id = created["id"]
        first = self.client.put(
            f"/api/v1/scenarios/{scenario_id}",
            json={
                "name": "Saved by tab one",
                "scenario": SCENARIO,
                "expected_revision": 1,
            },
        )
        self.assertEqual(first.status_code, 200)
        stale = self.client.put(
            f"/api/v1/scenarios/{scenario_id}",
            json={
                "name": "Stale edit from tab two",
                "scenario": SCENARIO,
                "expected_revision": 1,
            },
        )
        self.assertEqual(stale.status_code, 409)
        self.assertEqual(stale.json()["error"]["code"], "conflict")
        persisted = self.client.get(f"/api/v1/scenarios/{scenario_id}").json()
        self.assertEqual(persisted["name"], "Saved by tab one")
        self.assertEqual(persisted["revision"], 2)

    def test_update_without_expected_revision_remains_compatible(self):
        created = self.client.post(
            "/api/v1/scenarios",
            json={"name": "Original", "scenario": SCENARIO},
        ).json()
        response = self.client.put(
            f"/api/v1/scenarios/{created['id']}",
            json={"name": "Legacy client update", "scenario": SCENARIO},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["revision"], 2)

    def test_scenario_list_includes_revision(self):
        self.client.post(
            "/api/v1/scenarios",
            json={"name": "List revision", "scenario": SCENARIO},
        )
        response = self.client.get("/api/v1/scenarios")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["items"][0]["revision"], 1)


if __name__ == "__main__":
    unittest.main()
