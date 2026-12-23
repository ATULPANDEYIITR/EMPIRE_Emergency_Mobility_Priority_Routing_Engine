import unittest

from empire.engine import EmergencyRoutingEngine
from empire.models import RoadSegment, RouteRequest, ScenarioValidationError
from empire.scenario import engine_and_requests_from_dict


class RoutingEngineTests(unittest.TestCase):
    def setUp(self):
        self.engine = EmergencyRoutingEngine(
            ["A", "B", "C", "D"],
            [
                RoadSegment("A-B", "A", "B", 2),
                RoadSegment("B-D", "B", "D", 2),
                RoadSegment("A-C", "A", "C", 1),
                RoadSegment("C-D", "C", "D", 8),
            ],
        )

    def test_fastest_route_is_selected(self):
        plan = self.engine.plan_route(RouteRequest("R1", "A", "D", "ambulance", 5))
        self.assertEqual(plan.status, "planned")
        self.assertEqual(plan.path, ("A", "B", "D"))
        self.assertEqual(plan.road_ids, ("A-B", "B-D"))
        self.assertEqual(plan.estimated_travel_time_minutes, 4.0)

    def test_closed_road_is_not_used(self):
        engine = EmergencyRoutingEngine(
            ["A", "B", "C"],
            [
                RoadSegment("A-B", "A", "B", 1, is_open=False),
                RoadSegment("A-C", "A", "C", 4),
                RoadSegment("C-B", "C", "B", 2),
            ],
        )
        plan = engine.plan_route(RouteRequest("R1", "A", "B", "ambulance"))
        self.assertEqual(plan.path, ("A", "C", "B"))
        self.assertEqual(plan.estimated_travel_time_minutes, 6.0)

    def test_vehicle_access_restriction_is_respected(self):
        engine = EmergencyRoutingEngine(
            ["A", "B"],
            [RoadSegment("A-B", "A", "B", 1, allowed_vehicle_types=("fire",))],
        )
        plan = engine.plan_route(RouteRequest("R1", "A", "B", "ambulance"))
        self.assertEqual(plan.status, "unroutable")
        self.assertIsNone(plan.estimated_travel_time_minutes)

    def test_equal_cost_routes_have_deterministic_road_id_tie_break(self):
        engine = EmergencyRoutingEngine(
            ["A", "B", "C", "D"],
            [
                RoadSegment("Z-1", "A", "B", 1),
                RoadSegment("Z-2", "B", "D", 1),
                RoadSegment("A-1", "A", "C", 1),
                RoadSegment("A-2", "C", "D", 1),
            ],
        )
        plan = engine.plan_route(RouteRequest("R1", "A", "D", "ambulance"))
        self.assertEqual(plan.road_ids, ("A-1", "A-2"))

    def test_same_origin_and_destination_has_zero_cost(self):
        plan = self.engine.plan_route(RouteRequest("R1", "A", "A", "rescue"))
        self.assertEqual(plan.path, ("A",))
        self.assertEqual(plan.road_ids, ())
        self.assertEqual(plan.estimated_travel_time_minutes, 0.0)

    def test_unreachable_destination_is_reported(self):
        plan = self.engine.plan_route(RouteRequest("R1", "D", "A", "police"))
        self.assertEqual(plan.status, "unroutable")
        self.assertTrue(plan.reason)

    def test_batch_is_sorted_by_severity_then_vehicle_type(self):
        requests = [
            RouteRequest("POL-1", "A", "D", "police", 3),
            RouteRequest("FIRE-1", "A", "D", "fire", 3),
            RouteRequest("AMB-1", "A", "D", "ambulance", 5),
            RouteRequest("AMB-2", "A", "D", "ambulance", 3),
        ]
        plans = self.engine.plan_batch(requests)
        self.assertEqual(
            [plan.request_id for plan in plans],
            ["AMB-1", "AMB-2", "FIRE-1", "POL-1"],
        )

    def test_duplicate_request_ids_are_rejected(self):
        requests = [
            RouteRequest("SAME", "A", "D", "ambulance"),
            RouteRequest("SAME", "A", "B", "police"),
        ]
        with self.assertRaisesRegex(ScenarioValidationError, "duplicate request id"):
            self.engine.plan_batch(requests)

    def test_unknown_road_endpoint_is_rejected(self):
        with self.assertRaisesRegex(ScenarioValidationError, "unknown target node"):
            EmergencyRoutingEngine(["A"], [RoadSegment("A-X", "A", "X", 1)])

    def test_non_positive_or_non_finite_road_cost_is_rejected(self):
        for duration in (0, -1, float("inf"), float("nan")):
            with self.subTest(duration=duration):
                with self.assertRaises(ScenarioValidationError):
                    RoadSegment("bad", "A", "B", duration)

    def test_boolean_severity_is_rejected(self):
        with self.assertRaises(ScenarioValidationError):
            RouteRequest("R1", "A", "B", "ambulance", True)

    def test_scenario_parser_builds_engine_and_requests(self):
        engine, requests = engine_and_requests_from_dict(
            {
                "nodes": ["A", "B"],
                "roads": [{"id": "A-B", "source": "A", "target": "B", "travel_time_minutes": 3}],
                "requests": [
                    {"id": "R1", "origin": "A", "destination": "B", "vehicle_type": "ambulance"}
                ],
            }
        )
        self.assertEqual(engine.plan_batch(requests)[0].estimated_travel_time_minutes, 3.0)

    def test_scenario_requires_nodes_and_roads(self):
        with self.assertRaises(ScenarioValidationError):
            engine_and_requests_from_dict({"nodes": ["A"]})


if __name__ == "__main__":
    unittest.main()
