import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from empire.api import create_app
from empire.config import AppSettings


class APIRateLimitTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        settings = AppSettings(
            database_path=Path(self.directory.name) / "rate-limit.sqlite3",
            api_token=None,
            allowed_hosts=("testserver",),
            rate_limit_requests=2,
            rate_limit_window_seconds=60,
        )
        self.client = TestClient(create_app(settings=settings))

    def tearDown(self):
        self.client.close()
        self.directory.cleanup()

    def test_scenario_api_returns_429_when_quota_is_exceeded(self):
        self.assertEqual(self.client.get("/api/v1/scenarios").status_code, 200)
        self.assertEqual(self.client.get("/api/v1/audit").status_code, 200)
        limited = self.client.get("/api/v1/scenarios")
        self.assertEqual(limited.status_code, 429)
        self.assertEqual(limited.json()["error"]["code"], "rate_limited")
        self.assertGreaterEqual(int(limited.headers["retry-after"]), 1)
        self.assertRegex(limited.headers["x-request-id"], r"^[a-f0-9]{32}$")

    def test_liveness_and_readiness_are_not_rate_limited(self):
        self.client.get("/api/v1/scenarios")
        self.client.get("/api/v1/scenarios")
        limited = self.client.get("/api/v1/scenarios")
        self.assertEqual(limited.status_code, 429)
        self.assertEqual(self.client.get("/api/v1/healthz").status_code, 200)
        self.assertEqual(self.client.get("/api/v1/readyz").status_code, 200)

    def test_quota_is_disabled_by_default(self):
        settings = AppSettings(
            database_path=Path(self.directory.name) / "unlimited.sqlite3",
            api_token=None,
            allowed_hosts=("testserver",),
        )
        with TestClient(create_app(settings=settings)) as client:
            for _ in range(5):
                self.assertEqual(client.get("/api/v1/scenarios").status_code, 200)


if __name__ == "__main__":
    unittest.main()
