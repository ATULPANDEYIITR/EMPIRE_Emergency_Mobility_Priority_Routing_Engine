import csv
import io
import unittest

from empire.engine import EmergencyRoutingEngine
from empire.models import RoadSegment, RouteRequest
from empire.reporting import plan_summary, plans_to_csv


class RouteReportingTests(unittest.TestCase):
    def setUp(self):
        engine = EmergencyRoutingEngine(
            ["A", "B", "C"],
            [
                RoadSegment("R1", "A", "B", 2),
                RoadSegment("R2", "B", "C", 4),
            ],
        )
        self.plans = engine.plan_batch([
            RouteRequest("REQ-1", "A", "C", "ambulance", 5),
            RouteRequest("REQ-2", "C", "A", "police", 2),
        ])

    def test_csv_has_stable_columns_and_rows(self):
        decoded = plans_to_csv(self.plans).decode("utf-8")
        rows = list(csv.DictReader(io.StringIO(decoded)))
        self.assertEqual(
            list(rows[0]),
            [
                "request_id", "vehicle_type", "status", "priority_score",
                "estimated_travel_time_minutes", "path", "road_ids", "reason",
            ],
        )
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["status"], "planned")
        self.assertEqual(rows[1]["estimated_travel_time_minutes"], "")

    def test_csv_formula_prefix_is_neutralized(self):
        engine = EmergencyRoutingEngine(["=A", "B"], [RoadSegment("+R1", "=A", "B", 1)])
        plan = engine.plan_route(RouteRequest("@REQ", "=A", "B", "ambulance"))
        rows = list(csv.DictReader(io.StringIO(plans_to_csv([plan]).decode("utf-8"))))
        self.assertEqual(rows[0]["request_id"], "'@REQ")
        self.assertEqual(rows[0]["path"], "'=A -> B")
        self.assertEqual(rows[0]["road_ids"], "'+R1")

    def test_summary_statistics_ignore_unroutable_times(self):
        result = plan_summary(self.plans)
        self.assertEqual(result["total"], 2)
        self.assertEqual(result["planned"], 1)
        self.assertEqual(result["unroutable"], 1)
        self.assertEqual(result["mean_travel_time_minutes"], 6.0)
        self.assertEqual(result["median_travel_time_minutes"], 6.0)
        self.assertEqual(result["max_travel_time_minutes"], 6.0)

    def test_empty_summary_has_null_time_statistics(self):
        result = plan_summary([])
        self.assertEqual(result["total"], 0)
        self.assertIsNone(result["mean_travel_time_minutes"])
        self.assertIsNone(result["median_travel_time_minutes"])


if __name__ == "__main__":
    unittest.main()
