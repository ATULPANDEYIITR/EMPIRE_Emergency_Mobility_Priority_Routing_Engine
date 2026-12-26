import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from empire.api import create_app
from empire.config import AppSettings


class ScenarioPaginationAPITests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        settings = AppSettings(
            database_path=Path(self.directory.name) / "pagination.sqlite3",
            api_token=None,
            allowed_hosts=("testserver",),
        )
        self.client = TestClient(create_app(settings=settings))

    def tearDown(self):
        self.client.close()
        self.directory.cleanup()

    def create(self, name):
        return self.client.post(
            "/api/v1/scenarios",
            json={
                "name": name,
                "scenario": {"nodes": ["A"], "roads": [], "requests": []},
            },
        )

    def test_limit_and_offset_return_distinct_pages(self):
        for name in ("Alpha", "Bravo", "Charlie", "Delta"):
            self.assertEqual(self.create(name).status_code, 201)
        page_one = self.client.get("/api/v1/scenarios?limit=2&offset=0").json()
        page_two = self.client.get("/api/v1/scenarios?limit=2&offset=2").json()
        self.assertEqual(page_one["count"], 4)
        self.assertEqual(page_two["count"], 4)
        self.assertEqual(page_one["limit"], 2)
        self.assertEqual(page_two["offset"], 2)
        ids_one = {item["id"] for item in page_one["items"]}
        ids_two = {item["id"] for item in page_two["items"]}
        self.assertFalse(ids_one.intersection(ids_two))

    def test_name_filter_returns_matching_records_and_total(self):
        self.create("Central Hospital")
        self.create("Airport drill")
        response = self.client.get("/api/v1/scenarios?q=hospital")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["count"], 1)
        self.assertEqual(response.json()["items"][0]["name"], "Central Hospital")

    def test_invalid_page_size_is_rejected(self):
        response = self.client.get("/api/v1/scenarios?limit=101")
        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.json()["error"]["code"], "validation_failed")

    def test_negative_offset_is_rejected(self):
        response = self.client.get("/api/v1/scenarios?offset=-1")
        self.assertEqual(response.status_code, 422)

    def test_empty_page_has_zero_items_and_true_total(self):
        self.create("One")
        response = self.client.get("/api/v1/scenarios?limit=5&offset=100")
        self.assertEqual(response.json()["count"], 1)
        self.assertEqual(response.json()["items"], [])


if __name__ == "__main__":
    unittest.main()
