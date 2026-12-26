"""Safe, deterministic route-plan reporting helpers."""

from __future__ import annotations

import csv
import io
from collections.abc import Iterable

from .models import RoutePlan

CSV_COLUMNS = (
    "request_id",
    "vehicle_type",
    "status",
    "priority_score",
    "estimated_travel_time_minutes",
    "path",
    "road_ids",
    "reason",
)


def _spreadsheet_safe_text(value: str) -> str:
    """Neutralize formula-leading text fields for spreadsheet consumers."""
    if value.startswith(("=", "+", "-", "@", "\t", "\r")):
        return "'" + value
    return value


def plans_to_csv(plans: Iterable[RoutePlan]) -> bytes:
    """Serialize route plans to UTF-8 CSV with a stable column order."""
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=CSV_COLUMNS, lineterminator="\r\n")
    writer.writeheader()
    for plan in plans:
        writer.writerow(
            {
                "request_id": _spreadsheet_safe_text(plan.request_id),
                "vehicle_type": plan.vehicle_type,
                "status": plan.status,
                "priority_score": plan.priority_score,
                "estimated_travel_time_minutes": (
                    "" if plan.estimated_travel_time_minutes is None
                    else format(plan.estimated_travel_time_minutes, ".6g")
                ),
                "path": " -> ".join(_spreadsheet_safe_text(node) for node in plan.path),
                "road_ids": " | ".join(_spreadsheet_safe_text(road) for road in plan.road_ids),
                "reason": "" if plan.reason is None else _spreadsheet_safe_text(plan.reason),
            }
        )
    return output.getvalue().encode("utf-8")


def plan_summary(plans: Iterable[RoutePlan]) -> dict[str, int | float | None]:
    """Return deterministic aggregate counts and time statistics."""
    materialized = list(plans)
    durations = sorted(
        plan.estimated_travel_time_minutes
        for plan in materialized
        if plan.estimated_travel_time_minutes is not None
    )
    count = len(durations)
    if count == 0:
        mean = median = maximum = None
    else:
        mean = sum(durations) / count
        median = (
            durations[count // 2]
            if count % 2
            else (durations[count // 2 - 1] + durations[count // 2]) / 2
        )
        maximum = durations[-1]
    return {
        "total": len(materialized),
        "planned": sum(plan.status == "planned" for plan in materialized),
        "unroutable": sum(plan.status == "unroutable" for plan in materialized),
        "mean_travel_time_minutes": mean,
        "median_travel_time_minutes": median,
        "max_travel_time_minutes": maximum,
    }
