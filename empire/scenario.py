"""JSON scenario loading with strict schema checks and bounded file reads."""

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

SCENARIO_KEYS = frozenset({"nodes", "roads", "requests"})
ROAD_KEYS = frozenset(
    {"id", "source", "target", "travel_time_minutes", "is_open", "allowed_vehicle_types"}
)
REQUEST_KEYS = frozenset(
    {"id", "origin", "destination", "vehicle_type", "emergency_level"}
)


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


def _reject_unknown_keys(data: dict[str, Any], allowed: frozenset[str], context: str) -> None:
    unknown = sorted(set(data) - allowed)
    if unknown:
        names = ", ".join(unknown)
        raise ScenarioValidationError(f"{context} contains unsupported field(s): {names}")


def _unique_object_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ScenarioValidationError(f"duplicate JSON object key: {key}")
        result[key] = value
    return result


def _reject_nonstandard_constant(value: str) -> None:
    raise ScenarioValidationError(f"invalid JSON numeric constant: {value}")


def engine_and_requests_from_dict(data: Any) -> tuple[EmergencyRoutingEngine, list[RouteRequest]]:
    scenario = _object(data, "scenario")
    _reject_unknown_keys(scenario, SCENARIO_KEYS, "scenario")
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
        context = f"roads[{index}]"
        road = _object(raw_road, context)
        _reject_unknown_keys(road, ROAD_KEYS, context)
        allowed = road.get("allowed_vehicle_types")
        if allowed is not None and not isinstance(allowed, list):
            raise ScenarioValidationError(
                f"{context}.allowed_vehicle_types must be an array or null"
            )
        roads.append(
            RoadSegment(
                segment_id=_required(road, "id", context),
                source=_required(road, "source", context),
                target=_required(road, "target", context),
                travel_time_minutes=_required(road, "travel_time_minutes", context),
                is_open=road.get("is_open", True),
                allowed_vehicle_types=None if allowed is None else tuple(allowed),
            )
        )

    requests: list[RouteRequest] = []
    for index, raw_request in enumerate(raw_requests):
        context = f"requests[{index}]"
        request = _object(raw_request, context)
        _reject_unknown_keys(request, REQUEST_KEYS, context)
        requests.append(
            RouteRequest(
                request_id=_required(request, "id", context),
                origin=_required(request, "origin", context),
                destination=_required(request, "destination", context),
                vehicle_type=_required(request, "vehicle_type", context),
                emergency_level=request.get("emergency_level", 3),
            )
        )

    return EmergencyRoutingEngine(nodes, roads), requests


def load_scenario_dict(path: str | Path) -> dict[str, Any]:
    """Read and strictly parse a bounded UTF-8 scenario document."""
    scenario_path = Path(path)
    try:
        with scenario_path.open("rb") as source:
            raw_content = source.read(MAX_SCENARIO_BYTES + 1)
    except OSError as exc:
        raise ScenarioValidationError(f"cannot read scenario file: {exc}") from exc

    if len(raw_content) > MAX_SCENARIO_BYTES:
        raise ScenarioValidationError(
            f"scenario file exceeds the {MAX_SCENARIO_BYTES // (1024 * 1024)} MiB size limit"
        )
    try:
        content = raw_content.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ScenarioValidationError(
            f"scenario file is not valid UTF-8 at byte offset {exc.start}"
        ) from exc

    try:
        data = json.loads(
            content,
            object_pairs_hook=_unique_object_pairs,
            parse_constant=_reject_nonstandard_constant,
        )
    except json.JSONDecodeError as exc:
        raise ScenarioValidationError(
            f"invalid JSON at line {exc.lineno}, column {exc.colno}: {exc.msg}"
        ) from exc
    return _object(data, "scenario")


def load_scenario(path: str | Path) -> tuple[EmergencyRoutingEngine, list[RouteRequest]]:
    return engine_and_requests_from_dict(load_scenario_dict(path))
