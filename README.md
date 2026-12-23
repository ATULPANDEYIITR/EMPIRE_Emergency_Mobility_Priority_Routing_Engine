# EMPIRE: Emergency Mobility Priority Routing Engine

EMPIRE is an offline emergency-vehicle route-planning simulator. It calculates the fastest feasible path through a directed road network supplied as JSON, rejects closed roads and vehicle-ineligible links, and orders a batch of route requests by emergency severity.

> **Operational safety:** EMPIRE is a planning and development tool, not a live emergency dispatch system. It does not connect to traffic feeds, maps, emergency-service networks, dispatch consoles, or traffic signals. Its estimates are only as accurate as the supplied scenario. Never use its output as the sole basis for a real emergency response.

## Capabilities

- Fastest-path routing using Dijkstra's algorithm.
- Directed roads with positive travel-time estimates, open/closed status, and optional vehicle-type access rules.
- Supported vehicle classes: `ambulance`, `fire`, `police`, `rescue`, and `other`.
- Batch ordering by emergency level (1 to 5), with vehicle class as a deterministic tie-breaker and original input order retained for exact ties.
- Explicit `planned` and `unroutable` results, plus input validation for duplicate identifiers, unknown locations, unsupported vehicle types, invalid travel times, malformed JSON, and oversized scenario files.
- A Python command-line application and a matching C++17 routing library/demo.
- Standard-library Python tests and CTest-based C++ tests. No runtime Python dependencies are required.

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

## Quick start: C++17

```bash
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build --parallel
./build/empire_demo
```

On Windows, run `build\\Release\\empire_demo.exe` when using a multi-configuration generator such as Visual Studio. The reusable header is `cpp/include/empire/routing_engine.hpp`.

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

Each request requires a unique `id`, valid `origin` and `destination`, and a supported `vehicle_type`. `emergency_level` is an integer from 1 (lowest) to 5 (highest), defaulting to 3. Severity is the primary ordering key. Vehicle class breaks ties in this order: ambulance, fire, police, rescue, other. The engine does not reserve capacity or prevent two requests from using the same road.

The loader limits scenario files to 5 MiB, 10,000 nodes, 50,000 roads, and 10,000 requests. These are input-safety limits, not claims about operational scale.

## Output

Each plan contains the request ID, vehicle type, status, ordered node path, road segment IDs, estimated travel time in minutes, priority score, and an optional reason. An unreachable trip is returned with `status: "unroutable"`; it does not cause the entire batch to fail. The top-level output explicitly reports `live_traffic_used: false` and `dispatch_executed: false`.

## Tests

```bash
python3 -m unittest discover -s tests -v
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=ON
cmake --build build --parallel
ctest --test-dir build --output-on-failure
```

GitHub Actions runs the Python test suite, C++ build, and CTest suite on pushes and pull requests to `main`.

## Configuration

The road network and requests are supplied in the scenario JSON file. No API keys or environment variables are required. `.env.example` is retained as a configuration template for future integrations; do not put secrets in scenario files or commit real credentials.

## Architecture and safety

- `empire/` contains Python domain validation, routing, scenario loading, and the CLI.
- `cpp/include/empire/routing_engine.hpp` contains the reusable C++17 directed-graph routing engine.
- `cpp/src/` contains the C++ demonstration application.
- `tests/` and `cpp/tests/` cover routing, input validation, restrictions, deterministic tie-breaking, and CLI behavior.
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

There is no production endpoint or infrastructure configuration in the starter repository, so no hosted deployment is claimed. The Docker image packages the offline CLI for controlled environments. Before any operational integration, connect only authoritative road and incident data sources, validate data freshness and route restrictions with the responsible emergency services, provide human review and fail-safe procedures, and complete legal, security, privacy, and field-safety assessments. See `docs/deployment.md` and `docs/safety.md`.

## Troubleshooting

- **`cannot read scenario file`:** check the path and UTF-8 file access.
- **`invalid JSON`:** validate the scenario syntax and review the reported line and column.
- **`unknown ... node`:** make sure every road endpoint and request endpoint exists in `nodes` with the same spelling.
- **`unroutable`:** check directionality, road status, vehicle restrictions, and connectivity. Add a separate reverse road where required.
- **CMake cannot find a compiler:** install a C++17 compiler and CMake 3.20+, then configure the build directory again.

## Project status

This release provides a tested offline routing core and simulator. Live traffic integration, geographic map ingestion, real-world travel-time calibration, concurrent vehicle/capacity optimization, authenticated APIs, dispatch integration, and field validation are intentionally not represented as completed features.
