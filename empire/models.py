"""Validated domain models for the EMPIRE routing simulator."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Iterable


VEHICLE_TYPES = frozenset({"ambulance", "fire", "police", "rescue", "other"})
VEHICLE_TIE_BREAKER = {
    "ambulance": 4,
    "fire": 3,
    "police": 2,
    "rescue": 1,
    "other": 0,
}


class ScenarioValidationError(ValueError):
    """Raised when a scenario or routing request is invalid."""


def _required_text(value: object, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ScenarioValidationError(f"{field_name} must be a non-empty string")
    return value.strip()


@dataclass(frozen=True, slots=True)
class RoadSegment:
    """A directed road link with an estimated travel time in minutes."""

    segment_id: str
    source: str
    target: str
    travel_time_minutes: float
    is_open: bool = True
    allowed_vehicle_types: tuple[str, ...] | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "segment_id", _required_text(self.segment_id, "road id"))
        object.__setattr__(self, "source", _required_text(self.source, "road source"))
        object.__setattr__(self, "target", _required_text(self.target, "road target"))

        if isinstance(self.travel_time_minutes, bool):
            raise ScenarioValidationError("road travel_time_minutes must be a positive finite number")
        try:
            duration = float(self.travel_time_minutes)
        except (TypeError, ValueError) as exc:
            raise ScenarioValidationError(
                "road travel_time_minutes must be a positive finite number"
            ) from exc
        if not math.isfinite(duration) or duration <= 0:
            raise ScenarioValidationError("road travel_time_minutes must be a positive finite number")
        object.__setattr__(self, "travel_time_minutes", duration)

        if not isinstance(self.is_open, bool):
            raise ScenarioValidationError("road is_open must be a boolean")

        if self.allowed_vehicle_types is not None:
            if isinstance(self.allowed_vehicle_types, (str, bytes)):
                raise ScenarioValidationError("allowed_vehicle_types must be a list of vehicle types or null")
            try:
                allowed = tuple(_required_text(item, "allowed vehicle type") for item in self.allowed_vehicle_types)
            except TypeError as exc:
                raise ScenarioValidationError(
                    "allowed_vehicle_types must be a list of vehicle types or null"
                ) from exc
            if not allowed:
                raise ScenarioValidationError(
                    "allowed_vehicle_types cannot be empty; use null to allow every vehicle type"
                )
            if len(set(allowed)) != len(allowed):
                raise ScenarioValidationError("allowed_vehicle_types cannot contain duplicates")
            unknown = sorted(set(allowed) - VEHICLE_TYPES)
            if unknown:
                raise ScenarioValidationError(f"unsupported vehicle type(s): {', '.join(unknown)}")
            object.__setattr__(self, "allowed_vehicle_types", allowed)

    def permits(self, vehicle_type: str) -> bool:
        return self.allowed_vehicle_types is None or vehicle_type in self.allowed_vehicle_types


@dataclass(frozen=True, slots=True)
class RouteRequest:
    """A request to route one emergency or support vehicle."""

    request_id: str
    origin: str
    destination: str
    vehicle_type: str
    emergency_level: int = 3

    def __post_init__(self) -> None:
        object.__setattr__(self, "request_id", _required_text(self.request_id, "request id"))
        object.__setattr__(self, "origin", _required_text(self.origin, "request origin"))
        object.__setattr__(self, "destination", _required_text(self.destination, "request destination"))
        vehicle_type = _required_text(self.vehicle_type, "vehicle_type").lower()
        if vehicle_type not in VEHICLE_TYPES:
            raise ScenarioValidationError(
                f"vehicle_type must be one of: {', '.join(sorted(VEHICLE_TYPES))}"
            )
        object.__setattr__(self, "vehicle_type", vehicle_type)
        if isinstance(self.emergency_level, bool) or not isinstance(self.emergency_level, int):
            raise ScenarioValidationError("emergency_level must be an integer from 1 to 5")
        if not 1 <= self.emergency_level <= 5:
            raise ScenarioValidationError("emergency_level must be an integer from 1 to 5")

    @property
    def priority_score(self) -> int:
        """Severity is primary; vehicle type is a deterministic tie-breaker."""
        return self.emergency_level * 100 + VEHICLE_TIE_BREAKER[self.vehicle_type]


@dataclass(frozen=True, slots=True)
class RoutePlan:
    request_id: str
    vehicle_type: str
    status: str
    path: tuple[str, ...]
    road_ids: tuple[str, ...]
    estimated_travel_time_minutes: float | None
    priority_score: int
    reason: str | None = None

    def to_dict(self) -> dict[str, object]:
        return {
            "request_id": self.request_id,
            "vehicle_type": self.vehicle_type,
            "status": self.status,
            "path": list(self.path),
            "road_ids": list(self.road_ids),
            "estimated_travel_time_minutes": self.estimated_travel_time_minutes,
            "priority_score": self.priority_score,
            "reason": self.reason,
        }


def validate_unique_texts(values: Iterable[object], field_name: str) -> tuple[str, ...]:
    result = tuple(_required_text(value, field_name) for value in values)
    if not result:
        raise ScenarioValidationError("nodes must contain at least one location")
    if len(set(result)) != len(result):
        raise ScenarioValidationError(f"{field_name} cannot contain duplicates")
    return result
