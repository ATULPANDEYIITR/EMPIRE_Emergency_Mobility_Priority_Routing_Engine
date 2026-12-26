"""Command-line interface for scenario-based route planning."""

from __future__ import annotations

import argparse
import json
import sys

from .models import ScenarioValidationError
from .reporting import plans_to_csv
from .diagnostics import analyze_scenario
from .scenario import engine_and_requests_from_dict, load_scenario, load_scenario_dict


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="empire",
        description="Plan deterministic emergency-vehicle routes over a supplied road network.",
    )
    parser.add_argument("--scenario", required=True, help="Path to a UTF-8 JSON scenario file")
    parser.add_argument("--compact", action="store_true", help="Write compact JSON output")
    parser.add_argument(
        "--format",
        choices=("json", "csv"),
        default="json",
        help="Output format for route planning (default: json).",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--validate-only",
        action="store_true",
        help="Validate the scenario and report collection counts without route planning.",
    )
    mode.add_argument(
        "--diagnostics",
        action="store_true",
        help="Analyze graph structure and route feasibility without external data.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.format == "csv" and (args.validate_only or args.diagnostics):
        parser.error("--format csv is only available for route planning")
    try:
        if args.validate_only:
            data = load_scenario_dict(args.scenario)
            engine, requests = engine_and_requests_from_dict(data)
            result = {
                "valid": True,
                "nodes": len(engine.nodes),
                "roads": sum(len(roads) for roads in engine._adjacency.values()),
                "requests": len(requests),
                "live_traffic_used": False,
                "dispatch_executed": False,
            }
        elif args.diagnostics:
            result = analyze_scenario(load_scenario_dict(args.scenario))
        else:
            engine, requests = load_scenario(args.scenario)
            plans = engine.plan_batch(requests)
            result = {
                "planner": "EMPIRE offline emergency mobility routing simulator",
                "live_traffic_used": False,
                "dispatch_executed": False,
                "plans": [plan.to_dict() for plan in plans],
            }
    except ScenarioValidationError as exc:
        print(f"EMPIRE input error: {exc}", file=sys.stderr)
        return 2

    if args.format == "csv":
        sys.stdout.buffer.write(plans_to_csv(plans))
    else:
        print(json.dumps(result, indent=None if args.compact else 2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
