import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from empire.api import create_app
from empire.config import AppSettings


class APIContractTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database_path = Path(self.temp_dir.name) / "api-contract.sqlite3"
        self.settings = AppSettings(
            database_path=self.database_path,
            api_token=None,
            allowed_hosts=("testserver",),
        )
        self.client = TestClient(create_app(settings=self.settings))

    def tearDown(self):
        self.client.close()
        self.temp_dir.cleanup()

    def test_404_uses_stable_error_envelope_and_request_id(self):
        response = self.client.get(
            "/api/v1/scenarios/not-present",
            headers={"X-Request-ID": "support-case-4001"},
        )
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.headers["x-request-id"], "support-case-4001")
        self.assertEqual(
            response.json()["error"],
            {
                "code": "not_found",
                "message": "Scenario not found.",
                "request_id": "support-case-4001",
            },
        )

    def test_pydantic_validation_uses_stable_error_envelope(self):
        response = self.client.post(
            "/api/v1/scenarios",
            json={"name": "", "scenario": {}},
        )
        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.json()["error"]["code"], "validation_failed")
        self.assertRegex(response.json()["error"]["request_id"], r"^[a-f0-9]{32}$")
        self.assertTrue(response.json()["error"]["issues"])

    def test_bearer_failure_uses_stable_error_envelope(self):
        token_settings = AppSettings(
            database_path=Path(self.temp_dir.name) / "protected.sqlite3",
            api_token="a" * 40,
            allowed_hosts=("testserver",),
        )
        with TestClient(create_app(settings=token_settings)) as client:
            response = client.get("/api/v1/scenarios")
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json()["error"]["code"], "unauthorized")

    def test_body_limit_uses_stable_error_envelope(self):
        limited = AppSettings(
            database_path=Path(self.temp_dir.name) / "limited.sqlite3",
            api_token=None,
            allowed_hosts=("testserver",),
            max_api_body_bytes=1024,
        )
        with TestClient(create_app(settings=limited)) as client:
            response = client.post(
                "/api/v1/scenarios",
                content=b"x" * 1025,
                headers={"Content-Type": "application/json"},
            )
        self.assertEqual(response.status_code, 413)
        self.assertEqual(response.json()["error"]["code"], "payload_too_large")

    def test_invalid_request_id_is_not_reflected(self):
        response = self.client.get(
            "/api/v1/healthz",
            headers={"X-Request-ID": "bad value"},
        )
        self.assertNotEqual(response.headers["x-request-id"], "bad value")
        self.assertRegex(response.headers["x-request-id"], r"^[a-f0-9]{32}$")


if __name__ == "__main__":
    unittest.main()
