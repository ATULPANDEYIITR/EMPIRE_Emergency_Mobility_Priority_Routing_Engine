"""Strict, versioned scenario export and import helpers."""

from __future__ import annotations

import json
from typing import Any

from .models import ScenarioValidationError
from .scenario import MAX_SCENARIO_BYTES, engine_and_requests_from_dict

EXPORT_SCHEMA_VERSION = 1
EXPORT_KEYS = frozenset({"schema_version", "name", "scenario"})


class ScenarioTransferError(ValueError):
    """Raised when a scenario export cannot be safely imported or produced."""


def export_scenario(name: str, scenario: dict[str, Any]) -> bytes:
    """Validate a scenario and serialize a versioned portable JSON document."""
    if not isinstance(name, str) or not name.strip() or len(name.strip()) > 120:
        raise ScenarioTransferError("scenario name must contain 1 to 120 characters")
    try:
        engine_and_requests_from_dict(scenario)
        document = {
            "schema_version": EXPORT_SCHEMA_VERSION,
            "name": name.strip(),
            "scenario": scenario,
        }
        encoded = json.dumps(
            document,
            ensure_ascii=False,
            allow_nan=False,
            indent=2,
            sort_keys=True,
        ).encode("utf-8") + b"\n"
    except (ScenarioValidationError, TypeError, ValueError) as exc:
        raise ScenarioTransferError(str(exc)) from exc
    if len(encoded) > MAX_SCENARIO_BYTES:
        raise ScenarioTransferError("scenario export exceeds the 5 MiB size limit")
    return encoded


def _unique_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ScenarioTransferError(f"duplicate JSON object key: {key}")
        result[key] = value
    return result


def _reject_constant(value: str) -> None:
    raise ScenarioTransferError(f"invalid JSON numeric constant: {value}")


def import_scenario(raw: bytes) -> tuple[str, dict[str, Any]]:
    """Parse a portable export strictly and re-run full routing-domain validation."""
    if not isinstance(raw, bytes):
        raise ScenarioTransferError("scenario import content must be bytes")
    if len(raw) > MAX_SCENARIO_BYTES:
        raise ScenarioTransferError("scenario import exceeds the 5 MiB size limit")
    try:
        content = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ScenarioTransferError(
            f"scenario export is not valid UTF-8 at byte offset {exc.start}"
        ) from exc
    try:
        document = json.loads(
            content,
            object_pairs_hook=_unique_pairs,
            parse_constant=_reject_constant,
        )
    except json.JSONDecodeError as exc:
        raise ScenarioTransferError(
            f"invalid export JSON at line {exc.lineno}, column {exc.colno}: {exc.msg}"
        ) from exc
    if not isinstance(document, dict):
        raise ScenarioTransferError("scenario export must be a JSON object")
    unknown = sorted(set(document) - EXPORT_KEYS)
    missing = sorted(EXPORT_KEYS - set(document))
    if unknown:
        raise ScenarioTransferError(f"unsupported export field(s): {', '.join(unknown)}")
    if missing:
        raise ScenarioTransferError(f"scenario export is missing field(s): {', '.join(missing)}")
    version = document["schema_version"]
    if isinstance(version, bool) or version != EXPORT_SCHEMA_VERSION:
        raise ScenarioTransferError(
            f"unsupported scenario export schema version: {version!r}"
        )
    name = document["name"]
    scenario = document["scenario"]
    if not isinstance(name, str) or not name.strip() or len(name.strip()) > 120:
        raise ScenarioTransferError("scenario name must contain 1 to 120 characters")
    if not isinstance(scenario, dict):
        raise ScenarioTransferError("scenario must be a JSON object")
    try:
        engine_and_requests_from_dict(scenario)
    except ScenarioValidationError as exc:
        raise ScenarioTransferError(str(exc)) from exc
    return name.strip(), scenario
