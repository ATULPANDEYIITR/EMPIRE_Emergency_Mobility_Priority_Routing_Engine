import unittest

from empire.diagnostics import analyze_scenario

CONNECTED = {
    "nodes": ["A", "B", "C"],
    "roads": [
        {"id": "R1", "source": "A", "target": "B", "travel_time_minutes": 2},
        {"id": "R2", "source": "B", "target": "C", "travel_time_minutes": 3},
        {"id": "R3", "source": "A", "target": "C", "travel_time_minutes": 8, "is_open": False},
    ],
    "requests": [
        {"id": "AMB-1", "origin": "A", "destination": "C", "vehicle_type": "ambulance", "emergency_level": 5}
    ],
}


class ScenarioDiagnosticsTests(unittest.TestCase):
    def test_reports_network_counts_and_components(self):
        result = analyze_scenario(CONNECTED)
        self.assertEqual(result["network"]["nodes"], 3)
        self.assertEqual(result["network"]["roads"], 3)
        self.assertEqual(result["network"]["open_roads"], 2)
        self.assertEqual(result["network"]["closed_roads"], 1)
        self.assertEqual(result["network"]["weakly_connected_components"], [["A", "B", "C"]])
        self.assertFalse(result["live_traffic_used"])
        self.assertFalse(result["dispatch_executed"])

    def test_reports_isolated_locations_and_components(self):
        scenario = {
            "nodes": ["A", "B", "C"],
            "roads": [{"id": "R1", "source": "A", "target": "B", "travel_time_minutes": 2}],
            "requests": [],
        }
        result = analyze_scenario(scenario)
        self.assertEqual(result["network"]["isolated_nodes"], ["C"])
        self.assertEqual(
            result["network"]["weakly_connected_components"],
            [["A", "B"], ["C"]],
        )
        self.assertTrue(result["warnings"])

    def test_reports_vehicle_access_restrictions(self):
        scenario = {
            "nodes": ["A", "B"],
            "roads": [{
                "id": "R1",
                "source": "A",
                "target": "B",
                "travel_time_minutes": 1,
                "allowed_vehicle_types": ["ambulance"],
            }],
            "requests": [{
                "id": "POL-1",
                "origin": "A",
                "destination": "B",
                "vehicle_type": "police",
            }],
        }
        result = analyze_scenario(scenario)
        self.assertEqual(result["network"]["restricted_roads"], 1)
        self.assertEqual(result["requests"]["unroutable_request_ids"], ["POL-1"])

    def test_rejects_invalid_scenario(self):
        with self.assertRaises(ValueError):
            analyze_scenario({"nodes": [], "roads": []})


if __name__ == "__main__":
    unittest.main()
