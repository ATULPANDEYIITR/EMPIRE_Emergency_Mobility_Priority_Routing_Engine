"""Command-line interface for scenario-based route planning."""

from __future__ import annotations

import argparse
import json
import sys

from .models import ScenarioValidationError
from .scenario import load_scenario


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="empire",
        description="Plan deterministic emergency-vehicle routes over a supplied road network.",
    )
    parser.add_argument("--scenario", required=True, help="Path to a UTF-8 JSON scenario file")
    parser.add_argument("--compact", action="store_true", help="Write compact JSON output")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        engine, requests = load_scenario(args.scenario)
        plans = engine.plan_batch(requests)
    except ScenarioValidationError as exc:
        print(f"EMPIRE input error: {exc}", file=sys.stderr)
        return 2

    result = {
        "planner": "EMPIRE offline emergency mobility routing simulator",
        "live_traffic_used": False,
        "dispatch_executed": False,
        "plans": [plan.to_dict() for plan in plans],
    }
    print(json.dumps(result, indent=None if args.compact else 2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
