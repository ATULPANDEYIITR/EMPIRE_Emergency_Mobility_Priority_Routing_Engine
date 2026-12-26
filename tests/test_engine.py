import math
import random
import tempfile
import unittest
from pathlib import Path

from empire.engine import EmergencyRoutingEngine
from empire.models import RoadSegment, RouteRequest, ScenarioValidationError
from empire.scenario import (
    MAX_SCENARIO_BYTES,
    engine_and_requests_from_dict,
    load_scenario,
)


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

    def test_text_and_vehicle_type_normalization(self):
        engine = EmergencyRoutingEngine(
            [" A ", " B "],
            [RoadSegment(" R-1 ", " A ", " B ", 1, allowed_vehicle_types=(" ambulance ",))],
        )
        request = RouteRequest(" R-1 ", " A ", " B ", " AMBULANCE ", 5)
        self.assertEqual(request.request_id, "R-1")
        self.assertEqual(request.vehicle_type, "ambulance")
        plan = engine.plan_batch([request])[0]
        self.assertEqual(plan.path, ("A", "B"))
        self.assertEqual(plan.road_ids, ("R-1",))
        self.assertEqual(plan.priority_score, 504)

    def test_duplicate_nodes_after_normalization_are_rejected(self):
        with self.assertRaisesRegex(ScenarioValidationError, "node cannot contain duplicates"):
            EmergencyRoutingEngine(["A", " A "], [])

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

    def test_scenario_rejects_unknown_fields(self):
        with self.assertRaisesRegex(ScenarioValidationError, "unsupported field"):
            engine_and_requests_from_dict({"nodes": ["A"], "roads": [], "roadz": []})

    def test_scenario_rejects_duplicate_json_keys(self):
        payload = '{"nodes":["A"],"nodes":["B"],"roads":[]}'
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "duplicate.json"
            path.write_text(payload, encoding="utf-8")
            with self.assertRaisesRegex(ScenarioValidationError, "duplicate JSON object key"):
                load_scenario(path)

    def test_scenario_rejects_nonstandard_json_numbers(self):
        payload = (
            '{"nodes":["A","B"],"roads":[{"id":"R","source":"A","target":"B",'
            '"travel_time_minutes":NaN}]}'
        )
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "nan.json"
            path.write_text(payload, encoding="utf-8")
            with self.assertRaisesRegex(ScenarioValidationError, "invalid JSON numeric constant"):
                load_scenario(path)

    def test_scenario_rejects_invalid_utf8(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "invalid-utf8.json"
            path.write_bytes(b'{"nodes":["A"],"roads":[]}'+bytes([0xFF]))
            with self.assertRaisesRegex(ScenarioValidationError, "not valid UTF-8"):
                load_scenario(path)

    def test_scenario_file_size_is_enforced_during_read(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "large.json"
            path.write_bytes(b" " * (MAX_SCENARIO_BYTES + 1))
            with self.assertRaisesRegex(ScenarioValidationError, "exceeds the 5 MiB size limit"):
                load_scenario(path)

    def test_random_graph_distances_match_floyd_warshall(self):
        generator = random.Random(20261223)
        for graph_index in range(8):
            nodes = [f"N{index}" for index in range(6)]
            distances = [
                [0.0 if source == target else math.inf for target in range(len(nodes))]
                for source in range(len(nodes))
            ]
            roads = []
            for source in range(len(nodes)):
                for target in range(len(nodes)):
                    if source != target and generator.random() < 0.32:
                        duration = float(generator.randint(1, 15))
                        roads.append(
                            RoadSegment(
                                f"G{graph_index}-R{source}-{target}",
                                nodes[source],
                                nodes[target],
                                duration,
                            )
                        )
                        distances[source][target] = min(distances[source][target], duration)

            for middle in range(len(nodes)):
                for source in range(len(nodes)):
                    for target in range(len(nodes)):
                        distances[source][target] = min(
                            distances[source][target],
                            distances[source][middle] + distances[middle][target],
                        )

            engine = EmergencyRoutingEngine(nodes, roads)
            for source in range(len(nodes)):
                for target in range(len(nodes)):
                    plan = engine.plan_route(
                        RouteRequest(
                            f"G{graph_index}-{source}-{target}",
                            nodes[source],
                            nodes[target],
                            "ambulance",
                        )
                    )
                    expected = distances[source][target]
                    if math.isinf(expected):
                        self.assertEqual(plan.status, "unroutable")
                    else:
                        self.assertEqual(plan.status, "planned")
                        self.assertAlmostEqual(
                            plan.estimated_travel_time_minutes,
                            expected,
                            msg=f"graph {graph_index}, {nodes[source]} -> {nodes[target]}",
                        )


if __name__ == "__main__":
    unittest.main()
