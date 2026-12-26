import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from empire.api import create_app
from empire.config import AppSettings

TOKEN = "scenario-transfer-token-" + ("x" * 32)
SCENARIO = {
    "nodes": ["A", "B"],
    "roads": [{"id": "R1", "source": "A", "target": "B", "travel_time_minutes": 2}],
    "requests": [],
}


class ScenarioTransferAPITests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        settings = AppSettings(
            database_path=Path(self.directory.name) / "transfer.sqlite3",
            api_token=TOKEN,
            allowed_hosts=("testserver",),
        )
        self.client = TestClient(create_app(settings=settings))
        self.headers = {"Authorization": f"Bearer {TOKEN}"}

    def tearDown(self):
        self.client.close()
        self.directory.cleanup()

    def test_export_then_import_creates_independent_scenario(self):
        original = self.client.post(
            "/api/v1/scenarios",
            headers=self.headers,
            json={"name": "Portable drill", "scenario": SCENARIO},
        ).json()
        exported = self.client.get(
            f"/api/v1/scenarios/{original['id']}/export",
            headers=self.headers,
        )
        self.assertEqual(exported.status_code, 200)
        self.assertIn("attachment;", exported.headers["content-disposition"])
        self.assertIn("schema_version", exported.text)

        imported = self.client.post(
            "/api/v1/scenarios/import",
            headers={**self.headers, "Content-Type": "application/json"},
            content=exported.content,
        )
        self.assertEqual(imported.status_code, 201, imported.text)
        self.assertNotEqual(imported.json()["id"], original["id"])
        self.assertEqual(imported.json()["name"], "Portable drill")
        self.assertEqual(imported.json()["scenario"], SCENARIO)

    def test_export_missing_scenario_returns_not_found(self):
        response = self.client.get(
            "/api/v1/scenarios/missing/export", headers=self.headers
        )
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json()["error"]["code"], "not_found")

    def test_import_rejects_duplicate_json_keys(self):
        raw = (
            b'{"schema_version":1,"name":"First","name":"Second",'
            b'"scenario":{"nodes":["A"],"roads":[],"requests":[]}}'
        )
        response = self.client.post(
            "/api/v1/scenarios/import",
            headers={**self.headers, "Content-Type": "application/json"},
            content=raw,
        )
        self.assertEqual(response.status_code, 422)
        self.assertIn("duplicate JSON object key", response.json()["error"]["message"])

    def test_import_rejects_unsupported_schema_version(self):
        import json

        raw = json.dumps({
            "schema_version": 9,
            "name": "Future format",
            "scenario": SCENARIO,
        }).encode()
        response = self.client.post(
            "/api/v1/scenarios/import",
            headers={**self.headers, "Content-Type": "application/json"},
            content=raw,
        )
        self.assertEqual(response.status_code, 422)

    def test_transfer_endpoints_require_authentication(self):
        self.assertEqual(
            self.client.post("/api/v1/scenarios/import", content=b"{}").status_code,
            401,
        )
        self.assertEqual(
            self.client.get("/api/v1/scenarios/nope/export").status_code,
            401,
        )


if __name__ == "__main__":
    unittest.main()
