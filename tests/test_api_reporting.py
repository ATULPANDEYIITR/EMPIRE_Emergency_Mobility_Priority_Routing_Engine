import csv
import io
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from empire.api import create_app
from empire.config import AppSettings

TOKEN = "csv-report-token-" + ("x" * 32)


class RouteReportAPITests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        settings = AppSettings(
            database_path=Path(self.directory.name) / "reports.sqlite3",
            api_token=TOKEN,
            allowed_hosts=("testserver",),
        )
        self.client = TestClient(create_app(settings=settings))
        self.headers = {"Authorization": f"Bearer {TOKEN}"}

    def tearDown(self):
        self.client.close()
        self.directory.cleanup()

    def test_csv_report_downloads_and_neutralizes_formula_values(self):
        scenario = {
            "nodes": ["=ORIGIN", "DESTINATION"],
            "roads": [{
                "id": "+ROAD-1",
                "source": "=ORIGIN",
                "target": "DESTINATION",
                "travel_time_minutes": 2,
            }],
            "requests": [{
                "id": "@REQ-1",
                "origin": "=ORIGIN",
                "destination": "DESTINATION",
                "vehicle_type": "ambulance",
            }],
        }
        created = self.client.post(
            "/api/v1/scenarios",
            headers=self.headers,
            json={"name": "CSV report", "scenario": scenario},
        ).json()
        response = self.client.post(
            f"/api/v1/scenarios/{created['id']}/plan.csv",
            headers=self.headers,
        )
        self.assertEqual(response.status_code, 200, response.text)
        self.assertIn("text/csv", response.headers["content-type"])
        self.assertIn("attachment;", response.headers["content-disposition"])
        rows = list(csv.DictReader(io.StringIO(response.text)))
        self.assertEqual(rows[0]["request_id"], "'@REQ-1")
        self.assertEqual(rows[0]["path"], "'=ORIGIN -> DESTINATION")
        self.assertEqual(rows[0]["road_ids"], "'+ROAD-1")

    def test_csv_export_records_audit_event(self):
        created = self.client.post(
            "/api/v1/scenarios",
            headers=self.headers,
            json={
                "name": "Audit CSV",
                "scenario": {"nodes": ["A"], "roads": [], "requests": []},
            },
        ).json()
        response = self.client.post(
            f"/api/v1/scenarios/{created['id']}/plan.csv",
            headers=self.headers,
        )
        self.assertEqual(response.status_code, 200)
        audit = self.client.get(
            f"/api/v1/audit?scenario_id={created['id']}",
            headers=self.headers,
        ).json()
        self.assertIn("route.csv_exported", {row["event_type"] for row in audit["items"]})

    def test_csv_export_requires_authentication(self):
        response = self.client.post("/api/v1/scenarios/missing/plan.csv")
        self.assertEqual(response.status_code, 401)


if __name__ == "__main__":
    unittest.main()
