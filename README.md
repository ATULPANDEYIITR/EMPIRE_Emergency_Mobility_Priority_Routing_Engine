# EMPIRE: Emergency Mobility Priority Routing Engine

EMPIRE is an offline emergency-vehicle route-planning simulator. It calculates the fastest feasible path through a directed road network supplied as JSON, rejects closed roads and vehicle-ineligible links, and orders a batch of route requests by emergency severity.

> **Operational safety:** EMPIRE is a planning and development tool, not a live emergency dispatch system. It does not connect to traffic feeds, maps, emergency-service networks, dispatch consoles, or traffic signals. Its estimates are only as accurate as the supplied scenario. Never use its output as the sole basis for a real emergency response.

## Capabilities

- Fastest-path routing using Dijkstra's algorithm.
- Directed roads with positive travel-time estimates, open/closed status, and optional vehicle-type access rules.
- Supported vehicle classes: `ambulance`, `fire`, `police`, `rescue`, and `other`.
- Python and C++17 batch planners use the same priority score: `emergency_level * 100 + vehicle_tie_breaker`. Severity is primary; vehicle class breaks ties in the order ambulance, fire, police, rescue, other. Exact ties retain input order.
- Explicit `planned` and `unroutable` results. Unroutable requests remain visible in batch output.
- Strict input validation for duplicate identifiers and JSON keys, unknown fields and locations, unsupported vehicle types, invalid travel times, malformed UTF-8/JSON, non-standard numeric constants, and oversized scenario files.
- A formal JSON Schema at `schemas/scenario.schema.json`.
- A Python command-line application, reusable C++17 routing library/demo, and optional local browser application.
- Optional FastAPI/SQLite web layer with scenario management, API access, health/readiness checks, and a responsive frontend.
- Paginated scenario search, optimistic revisions, and idempotent create requests.
- Minimal audit history, versioned scenario import/export, offline network diagnostics, and CSV route reports.
- SQLite migrations, integrity checks, online backup, and explicit dry-run-first retention cleanup.
- CLI validation-only, network diagnostics, JSON, and CSV report modes.
- The routing core retains zero third-party runtime dependencies; the web application is installed as an optional extra.

## Requirements

- Python 3.10 or newer.
- CMake 3.20 or newer and a C++17 compiler for the C++ build.
- Docker is optional.

## Quick start: Python

Run from the repository root:

```bash
python3 main.py --scenario examples/lucknow_demo.json
```

Or install the local command-line entry point:

```bash
python3 -m pip install -e .
empire --scenario examples/lucknow_demo.json
```

The command writes a JSON result to standard output. Use `--compact` for single-line JSON:

```bash
python3 main.py --scenario examples/lucknow_demo.json --compact
```

A non-zero exit code is returned for invalid input. Validation errors are written to standard error.

## Quick start: local web application

Install the optional application and development dependencies:

```bash
python -m pip install -e ".[app,dev]"
```

Start the local browser application:

```bash
empire-web
```

Open http://127.0.0.1:8000. The app creates, edits, lists, and deletes named scenarios in a local SQLite database, then plans their route requests. API documentation is available at http://127.0.0.1:8000/api/docs. See [docs/application.md](docs/application.md) for API examples and persistence details.

For the containerized local app, copy `.env.example` to `.env`, optionally set a strong API token, then run:

```bash
docker compose up --build -d
docker compose ps
```

The service is published on 127.0.0.1:8000 by default and stores scenario data in a persistent Docker volume. Stopping the service does not delete that volume.

## Quick start: C++17

```bash
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build --parallel
./build/empire_demo
```

On Windows, run `build/Release/empire_demo.exe` when using a multi-configuration generator such as Visual Studio. The reusable header is `cpp/include/empire/routing_engine.hpp`. The C++ API exposes `plan_route()` for an individual trip and `plan_batch()` for urgency-ordered route requests.

## Scenario format

A scenario is a UTF-8 JSON object with `nodes`, `roads`, and optional `requests` arrays.

```json
{
  "nodes": ["Hospital", "Junction", "Incident"],
  "roads": [
    {"id": "RD-1", "source": "Hospital", "target": "Junction", "travel_time_minutes": 3.5},
    {
      "id": "RD-2",
      "source": "Junction",
      "target": "Incident",
      "travel_time_minutes": 4,
      "is_open": true,
      "allowed_vehicle_types": ["ambulance", "fire", "police", "rescue"]
    }
  ],
  "requests": [
    {
      "id": "AMB-001",
      "origin": "Hospital",
      "destination": "Incident",
      "vehicle_type": "ambulance",
      "emergency_level": 5
    }
  ]
}
```

`nodes` must contain unique non-empty strings. Road `id`, `source`, and `target` are required. `travel_time_minutes` must be a positive finite number. `is_open` defaults to `true`. `allowed_vehicle_types` may be omitted or `null` to allow all supported vehicle classes; when supplied, it must be a non-empty list of supported class names. Roads are directed, so a reverse road must be entered separately.

Each request requires a unique `id`, valid `origin` and `destination`, and a supported `vehicle_type`. `emergency_level` is an integer from 1 (lowest) to 5 (highest), defaulting to 3. A higher severity always outranks a lower severity, regardless of vehicle class. The engine does not reserve capacity or prevent two requests from using the same road. Text identifiers and location names are trimmed at the edges in both implementations. Request vehicle types are case-insensitive and normalized to lowercase; road allow-list entries are trimmed and must use the documented lowercase vehicle names.

The loader limits scenario files to 5 MiB, 10,000 nodes, 50,000 roads, and 10,000 requests. These are input-safety limits, not claims about operational scale.

## JSON Schema

The repository includes a Draft 2020-12 schema at `schemas/scenario.schema.json`. It defines the top-level structure, field types, supported vehicle classes, numeric ranges, and collection-size limits. The Python loader applies additional checks that JSON Schema cannot conveniently express, including duplicate IDs, duplicate object keys, normalized node-name collisions, and graph endpoint references.

## Output

Each plan contains the request ID, vehicle type, status, ordered node path, road segment IDs, estimated travel time in minutes, priority score, and an optional reason. An unreachable trip is returned with `status: "unroutable"`; it does not cause the entire batch to fail. The top-level output explicitly reports `live_traffic_used: false` and `dispatch_executed: false`.

## Tests

Install the web and development dependencies, including FastAPI, HTTPX, Ruff, and the JSON Schema validator:

```bash
python3 -m pip install -e ".[app,dev]"
```

Run the full local test suites:

```bash
python3 -m unittest discover -s tests -v
ruff check empire tests scripts main.py
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=ON
cmake --build build --parallel
ctest --test-dir build --output-on-failure
```

Python tests include deterministic random-graph distance comparisons against an independent Floyd-Warshall reference. C++ tests cover route selection, road restrictions, batch priority, stable tie ordering, invalid requests, and unroutable requests. GitHub Actions also builds and runs the Docker image smoke test.

Dependabot checks GitHub Actions and pip dependencies weekly. Workflow actions are pinned to verified release commit SHAs; review Dependabot pull requests and require the normal CI checks before merging updates.

## Configuration

The CLI reads the road network and requests from scenario JSON. The optional web app uses `EMPIRE_DB_PATH` for SQLite persistence, `EMPIRE_API_TOKEN` for optional bearer-token protection, and `EMPIRE_ALLOWED_HOSTS` for Host validation. Docker Compose also uses `EMPIRE_PORT`. Optional process-local quotas use `EMPIRE_RATE_LIMIT_REQUESTS` (default 0, disabled) and `EMPIRE_RATE_LIMIT_WINDOW_SECONDS` (default 60). These quotas are not distributed controls. See [.env.example](.env.example) and [docs/application.md](docs/application.md). Do not put real credentials or operationally sensitive data in scenario files, and never commit `.env`.

## Architecture and safety

- `empire/` contains Python domain validation, routing, bounded scenario loading, the CLI, SQLite repository, optional FastAPI service, and packaged browser assets.
- `schemas/scenario.schema.json` defines the external JSON contract.
- `cpp/include/empire/routing_engine.hpp` contains the reusable C++17 routing and batch-priority engine.
- `cpp/src/` contains the C++ demonstration application.
- `tests/` and `cpp/tests/` cover routing, input validation, restrictions, deterministic tie-breaking, priority ordering, schema validation, CLI behavior, API persistence/authentication, and web readiness.

## Documentation

- [Architecture](docs/architecture.md)
- [Application and API user guide](docs/application.md)
- [Scenario transfer](docs/scenario-transfer.md)
- [Network diagnostics](docs/network-diagnostics.md)
- [Route reports](docs/route-reports.md)
- [Audit history](docs/audit-history.md)
- [API error contract](docs/api-errors.md)
- [Database schema and migrations](docs/database.md), [migration policy](docs/database-migrations.md), and [maintenance runbook](docs/runbooks/database-maintenance.md)
- [Retention cleanup](docs/runbooks/retention-cleanup.md)
- [Developer guide](docs/developer.md)
- [Deployment](docs/deployment.md)
- [Security](docs/security.md)
- [Safety boundaries](docs/safety.md)
- [Implementation plan](PLAN.md) and [development progress](PROGRESS.md)
- `docs/architecture.md` describes the design. `docs/safety.md` documents operating assumptions and boundaries.

## Container image

Build a local image:

```bash
docker build -t empire-routing:local .
```

Run the included sample:

```bash
docker run --rm empire-routing:local --scenario examples/lucknow_demo.json
```

The image runs as an unprivileged user. This repository does not publish images or deploy to a hosted environment.

## Deployment and integration

The repository now includes a separately built local web application image and Docker Compose configuration. This is a self-hosted, single-operator deployment profile, not a hosted production emergency dispatch service. The web app binds to localhost by default, persists scenarios in SQLite, and supports optional bearer-token protection. Remote deployment requires a TLS reverse proxy, secret management, host allow-list configuration, network controls, and a security review. Before any operational integration, connect only authoritative road and incident data sources, validate data freshness and route restrictions with responsible emergency services, provide human review and fail-safe procedures, and complete legal, security, privacy, and field-safety assessments. See [docs/deployment.md](docs/deployment.md), [docs/application.md](docs/application.md), [docs/security.md](docs/security.md), and [docs/safety.md](docs/safety.md).

## Troubleshooting

- **`cannot read scenario file`:** check the path and UTF-8 file access.
- **`scenario file is not valid UTF-8`:** save the JSON file as UTF-8.
- **`invalid JSON`:** validate the scenario syntax and review the reported line and column.
- **`duplicate JSON object key`:** remove repeated property names; the loader does not accept last-key-wins behavior.
- **`contains unsupported field(s)`:** check spelling against the scenario schema.
- **`unknown ... node`:** make sure every road endpoint and request endpoint exists in `nodes` with the same spelling.
- **`unroutable`:** check directionality, road status, vehicle restrictions, and connectivity. Add a separate reverse road where required.
- **CMake cannot find a compiler:** install a C++17 compiler and CMake 3.20+, then configure the build directory again.

## Project status

This release provides an offline routing core, CLI, optional local web app, scenario persistence, and a versioned JSON API. The API supports optional single-token protection but not accounts or role-based permissions. Live traffic integration, geographic map ingestion, real-world travel-time calibration, concurrent vehicle/capacity optimization, dispatch integration, TLS termination, and field validation remain outside the delivered scope.
