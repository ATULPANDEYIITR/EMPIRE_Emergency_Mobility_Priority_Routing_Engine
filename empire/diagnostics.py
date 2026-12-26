"""Explain structural characteristics of a supplied EMPIRE road network."""

from __future__ import annotations

from collections import Counter
from typing import Any

from .models import ScenarioValidationError
from .scenario import engine_and_requests_from_dict


def analyze_scenario(data: dict[str, Any]) -> dict[str, Any]:
    """Return descriptive graph and request diagnostics without external data."""
    try:
        engine, requests = engine_and_requests_from_dict(data)
    except ScenarioValidationError:
        raise

    nodes = set(engine.nodes)
    incoming = {node: 0 for node in nodes}
    outgoing = {node: 0 for node in nodes}
    parent = {node: node for node in nodes}

    def find(node: str) -> str:
        while parent[node] != node:
            parent[node] = parent[parent[node]]
            node = parent[node]
        return node

    def union(left: str, right: str) -> None:
        root_left = find(left)
        root_right = find(right)
        if root_left != root_right:
            parent[max(root_left, root_right)] = min(root_left, root_right)

    raw_roads = data["roads"]
    open_count = 0
    closed_count = 0
    restricted_count = 0
    for road in raw_roads:
        if road.get("is_open", True) is False:
            closed_count += 1
            continue
        open_count += 1
        source = road["source"].strip()
        target = road["target"].strip()
        outgoing[source] += 1
        incoming[target] += 1
        union(source, target)
        if road.get("allowed_vehicle_types") is not None:
            restricted_count += 1

    components: dict[str, list[str]] = {}
    for node in nodes:
        components.setdefault(find(node), []).append(node)
    normalized_components = sorted(
        (sorted(component) for component in components.values()),
        key=lambda component: component[0],
    )
    isolated = sorted(
        node for node in nodes if incoming[node] == 0 and outgoing[node] == 0
    )
    request_counts = Counter(request.vehicle_type for request in requests)
    plans = engine.plan_batch(requests)
    unroutable = [plan.request_id for plan in plans if plan.status == "unroutable"]
    warnings: list[str] = []
    if isolated:
        warnings.append(f"{len(isolated)} location(s) have no open road connection.")
    if closed_count:
        warnings.append(f"{closed_count} road segment(s) are marked closed.")
    if len(normalized_components) > 1:
        warnings.append(
            f"The open road network contains {len(normalized_components)} weakly connected components."
        )
    if unroutable:
        warnings.append(f"{len(unroutable)} route request(s) have no feasible path.")

    return {
        "network": {
            "nodes": len(nodes),
            "roads": len(raw_roads),
            "open_roads": open_count,
            "closed_roads": closed_count,
            "restricted_roads": restricted_count,
            "weakly_connected_components": normalized_components,
            "isolated_nodes": isolated,
        },
        "requests": {
            "total": len(requests),
            "by_vehicle_type": dict(sorted(request_counts.items())),
            "planned": len(plans) - len(unroutable),
            "unroutable": len(unroutable),
            "unroutable_request_ids": unroutable,
        },
        "warnings": warnings,
        "live_traffic_used": False,
        "dispatch_executed": False,
    }
