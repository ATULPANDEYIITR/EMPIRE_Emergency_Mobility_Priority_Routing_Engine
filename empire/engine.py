"""Deterministic shortest-path and emergency request prioritisation."""

from __future__ import annotations

import heapq
import math
from collections import defaultdict
from typing import Iterable

from .models import (
    RoadSegment,
    RoutePlan,
    RouteRequest,
    ScenarioValidationError,
    validate_unique_texts,
)


class EmergencyRoutingEngine:
    """Plan fastest feasible routes over a directed, user-supplied road graph.

    This simulator does not query live traffic, reserve road capacity, control
    signals, or dispatch vehicles. A route is only as reliable as its input data.
    """

    def __init__(self, nodes: Iterable[str], roads: Iterable[RoadSegment]) -> None:
        self.nodes = frozenset(validate_unique_texts(nodes, "node"))
        self._adjacency: dict[str, list[RoadSegment]] = defaultdict(list)
        seen_road_ids: set[str] = set()

        for road in roads:
            if not isinstance(road, RoadSegment):
                raise ScenarioValidationError("every road must be a RoadSegment")
            if road.segment_id in seen_road_ids:
                raise ScenarioValidationError(f"duplicate road id: {road.segment_id}")
            seen_road_ids.add(road.segment_id)
            if road.source not in self.nodes:
                raise ScenarioValidationError(
                    f"road {road.segment_id} references unknown source node: {road.source}"
                )
            if road.target not in self.nodes:
                raise ScenarioValidationError(
                    f"road {road.segment_id} references unknown target node: {road.target}"
                )
            self._adjacency[road.source].append(road)

        for outgoing in self._adjacency.values():
            outgoing.sort(key=lambda road: (road.target, road.segment_id))

    def plan_route(self, request: RouteRequest) -> RoutePlan:
        if not isinstance(request, RouteRequest):
            raise ScenarioValidationError("request must be a RouteRequest")
        self._validate_endpoints(request)

        if request.origin == request.destination:
            return RoutePlan(
                request_id=request.request_id,
                vehicle_type=request.vehicle_type,
                status="planned",
                path=(request.origin,),
                road_ids=(),
                estimated_travel_time_minutes=0.0,
                priority_score=request.priority_score,
            )

        # The road-id sequence provides deterministic ordering for equal costs.
        best: dict[str, tuple[float, tuple[str, ...]]] = {request.origin: (0.0, ())}
        previous: dict[str, tuple[str, str]] = {}
        queue: list[tuple[float, tuple[str, ...], str]] = [(0.0, (), request.origin)]

        while queue:
            elapsed, route_key, node = heapq.heappop(queue)
            if best.get(node) != (elapsed, route_key):
                continue
            if node == request.destination:
                break

            for road in self._adjacency.get(node, ()):
                if not road.is_open or not road.permits(request.vehicle_type):
                    continue
                candidate_time = elapsed + road.travel_time_minutes
                if not math.isfinite(candidate_time):
                    continue
                candidate_key = route_key + (road.segment_id,)
                candidate = (candidate_time, candidate_key)
                if candidate < best.get(road.target, (math.inf, ())):
                    best[road.target] = candidate
                    previous[road.target] = (node, road.segment_id)
                    heapq.heappush(queue, (candidate_time, candidate_key, road.target))

        if request.destination not in best:
            return RoutePlan(
                request_id=request.request_id,
                vehicle_type=request.vehicle_type,
                status="unroutable",
                path=(),
                road_ids=(),
                estimated_travel_time_minutes=None,
                priority_score=request.priority_score,
                reason="No open route permits this vehicle type between the requested locations.",
            )

        nodes_reversed = [request.destination]
        roads_reversed: list[str] = []
        cursor = request.destination
        while cursor != request.origin:
            parent, road_id = previous[cursor]
            nodes_reversed.append(parent)
            roads_reversed.append(road_id)
            cursor = parent

        return RoutePlan(
            request_id=request.request_id,
            vehicle_type=request.vehicle_type,
            status="planned",
            path=tuple(reversed(nodes_reversed)),
            road_ids=tuple(reversed(roads_reversed)),
            estimated_travel_time_minutes=best[request.destination][0],
            priority_score=request.priority_score,
        )

    def plan_batch(self, requests: Iterable[RouteRequest]) -> list[RoutePlan]:
        """Plan requests in urgency order, preserving input order for ties."""
        indexed_requests = list(enumerate(requests))
        seen_request_ids: set[str] = set()
        for _, request in indexed_requests:
            if not isinstance(request, RouteRequest):
                raise ScenarioValidationError("every request must be a RouteRequest")
            self._validate_endpoints(request)
            if request.request_id in seen_request_ids:
                raise ScenarioValidationError(f"duplicate request id: {request.request_id}")
            seen_request_ids.add(request.request_id)

        indexed_requests.sort(key=lambda item: (-item[1].priority_score, item[0]))
        return [self.plan_route(request) for _, request in indexed_requests]

    def _validate_endpoints(self, request: RouteRequest) -> None:
        if request.origin not in self.nodes:
            raise ScenarioValidationError(f"unknown request origin: {request.origin}")
        if request.destination not in self.nodes:
            raise ScenarioValidationError(f"unknown request destination: {request.destination}")
