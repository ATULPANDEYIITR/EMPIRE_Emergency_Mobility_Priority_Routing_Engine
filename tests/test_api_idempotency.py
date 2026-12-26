import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from empire.api import create_app
from empire.config import AppSettings

SCENARIO = {"nodes": ["A"], "roads": [], "requests": []}


class IdempotencyAPITests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        settings = AppSettings(
            database_path=Path(self.directory.name) / "idempotency-api.sqlite3",
            api_token=None,
            allowed_hosts=("testserver",),
        )
        self.client = TestClient(create_app(settings=settings))

    def tearDown(self):
        self.client.close()
        self.directory.cleanup()

    def create(self, name, key, scenario=None):
        return self.client.post(
            "/api/v1/scenarios",
            headers={"Idempotency-Key": key},
            json={"name": name, "scenario": scenario or SCENARIO},
        )

    def test_repeated_request_returns_original_scenario(self):
        first = self.create("Retry", "api-create-001")
        second = self.create("Retry", "api-create-001")
        self.assertEqual(first.status_code, 201)
        self.assertEqual(second.status_code, 201)
        self.assertEqual(first.json()["id"], second.json()["id"])
        self.assertEqual(first.headers["idempotency-replayed"], "false")
        self.assertEqual(second.headers["idempotency-replayed"], "true")
        self.assertEqual(self.client.get("/api/v1/scenarios").json()["count"], 1)

    def test_reused_key_with_changed_payload_returns_conflict(self):
        self.assertEqual(self.create("Original", "api-create-002").status_code, 201)
        conflict = self.create(
            "Changed",
            "api-create-002",
            {"nodes": ["B"], "roads": [], "requests": []},
        )
        self.assertEqual(conflict.status_code, 409)
        self.assertEqual(conflict.json()["error"]["code"], "conflict")
        self.assertEqual(self.client.get("/api/v1/scenarios").json()["count"], 1)

    def test_invalid_idempotency_key_returns_validation_error(self):
        response = self.create("Bad key", "contains spaces")
        self.assertEqual(response.status_code, 422)
        self.assertEqual(self.client.get("/api/v1/scenarios").json()["count"], 0)

    def test_create_without_key_remains_supported(self):
        response = self.client.post(
            "/api/v1/scenarios",
            json={"name": "Legacy client", "scenario": SCENARIO},
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.headers["idempotency-replayed"], "false")

    def test_replay_does_not_duplicate_audit_events(self):
        self.create("Audited retry", "audit-retry-1")
        self.create("Audited retry", "audit-retry-1")
        events = self.client.get("/api/v1/audit")
        self.assertEqual(events.json()["count"], 1)

    def test_idempotency_header_is_not_reflected_in_response(self):
        response = self.create("No echo", "secret-key-marker-abc")
        self.assertNotIn("secret-key-marker-abc", response.text)
        self.assertNotIn("secret-key-marker-abc", response.headers.values())


if __name__ == "__main__":
    unittest.main()
