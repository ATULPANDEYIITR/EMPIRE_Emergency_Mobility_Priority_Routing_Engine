"""JSON scenario loading with explicit size and schema limits."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .engine import EmergencyRoutingEngine
from .models import RoadSegment, RouteRequest, ScenarioValidationError


MAX_SCENARIO_BYTES = 5 * 1024 * 1024
MAX_NODES = 10_000
MAX_ROADS = 50_000
MAX_REQUESTS = 10_000


def _object(value: Any, name: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ScenarioValidationError(f"{name} must be a JSON object")
    return value


def _array(value: Any, name: str) -> list[Any]:
    if not isinstance(value, list):
        raise ScenarioValidationError(f"{name} must be a JSON array")
    return value


def _required(data: dict[str, Any], field: str, context: str) -> Any:
    if field not in data:
        raise ScenarioValidationError(f"{context} is missing required field: {field}")
    return data[field]


def engine_and_requests_from_dict(data: Any) -> tuple[EmergencyRoutingEngine, list[RouteRequest]]:
    scenario = _object(data, "scenario")
    nodes = _array(_required(scenario, "nodes", "scenario"), "nodes")
    raw_roads = _array(_required(scenario, "roads", "scenario"), "roads")
    raw_requests = _array(scenario.get("requests", []), "requests")
    if not 1 <= len(nodes) <= MAX_NODES:
        raise ScenarioValidationError(f"nodes must contain between 1 and {MAX_NODES} entries")
    if len(raw_roads) > MAX_ROADS:
        raise ScenarioValidationError(f"roads cannot exceed {MAX_ROADS} entries")
    if len(raw_requests) > MAX_REQUESTS:
        raise ScenarioValidationError(f"requests cannot exceed {MAX_REQUESTS} entries")

    roads: list[RoadSegment] = []
    for index, raw_road in enumerate(raw_roads):
        road = _object(raw_road, f"roads[{index}]")
        allowed = road.get("allowed_vehicle_types")
        if allowed is not None and not isinstance(allowed, list):
            raise ScenarioValidationError(
                f"roads[{index}].allowed_vehicle_types must be an array or null"
            )
        roads.append(
            RoadSegment(
                segment_id=_required(road, "id", f"roads[{index}]"),
                source=_required(road, "source", f"roads[{index}]"),
                target=_required(road, "target", f"roads[{index}]"),
                travel_time_minutes=_required(road, "travel_time_minutes", f"roads[{index}]"),
                is_open=road.get("is_open", True),
                allowed_vehicle_types=None if allowed is None else tuple(allowed),
            )
        )

    requests: list[RouteRequest] = []
    for index, raw_request in enumerate(raw_requests):
        request = _object(raw_request, f"requests[{index}]")
        requests.append(
            RouteRequest(
                request_id=_required(request, "id", f"requests[{index}]"),
                origin=_required(request, "origin", f"requests[{index}]"),
                destination=_required(request, "destination", f"requests[{index}]"),
                vehicle_type=_required(request, "vehicle_type", f"requests[{index}]"),
                emergency_level=request.get("emergency_level", 3),
            )
        )

    return EmergencyRoutingEngine(nodes, roads), requests


def load_scenario(path: str | Path) -> tuple[EmergencyRoutingEngine, list[RouteRequest]]:
    scenario_path = Path(path)
    try:
        size = scenario_path.stat().st_size
        if size > MAX_SCENARIO_BYTES:
            raise ScenarioValidationError(
                f"scenario file exceeds the {MAX_SCENARIO_BYTES // (1024 * 1024)} MiB size limit"
            )
        content = scenario_path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ScenarioValidationError(f"cannot read scenario file: {exc}") from exc
    try:
        data = json.loads(content)
    except json.JSONDecodeError as exc:
        raise ScenarioValidationError(
            f"invalid JSON at line {exc.lineno}, column {exc.colno}: {exc.msg}"
        ) from exc
    return engine_and_requests_from_dict(data)
