# Architecture

## Scope

EMPIRE is a deterministic offline route planner over a supplied directed graph. Python provides JSON input, validation, shortest-path routing, and batch request handling. C++17 provides the same shortest-path and batch-priority behavior through a reusable header and demonstration executable. Neither implementation accesses external mapping or traffic systems.

## Processing flow

1. **Scenario input:** `empire.scenario` reads at most 5 MiB from the input file, decodes strict UTF-8, rejects duplicate JSON object keys and non-standard numeric constants, and validates the top-level arrays and object properties.
2. **Schema contract:** `schemas/scenario.schema.json` describes the Draft 2020-12 JSON structure, field types, supported vehicle classes, and collection bounds. The loader adds semantic checks for unique identifiers, normalized locations, and graph endpoint references.
3. **Domain model:** immutable `RoadSegment` and `RouteRequest` values keep identifiers, vehicle classes, road state, and emergency levels valid before planning starts. Python and C++ trim leading/trailing whitespace from identifiers and location names; request vehicle classes are normalized to lowercase in both implementations. Road allow-list entries are trimmed but must use the documented lowercase class names.
4. **Graph construction:** `EmergencyRoutingEngine` stores outgoing directed links and orders them consistently for deterministic processing.
5. **Route calculation:** Dijkstra's algorithm minimizes the sum of positive estimated travel-time costs. Closed links and links that do not permit the requested vehicle type are skipped. Equal-cost alternatives use the lexicographically smallest road-ID sequence.
6. **Batch ordering:** Python and C++ sort requests using `emergency_level * 100 + vehicle_tie_breaker`. Vehicle tie-break values are ambulance 4, fire 3, police 2, rescue 1, and other 0. Stable ordering preserves input order when scores match. An unroutable request remains in the returned batch.
7. **Output:** the Python CLI emits JSON containing the route, cost, priority, status, and explicit flags indicating that live traffic and dispatch execution are not used. The C++ demo prints the same priority order and route details.

## Complexity

For a graph with V locations and E roads, each route calculation uses a binary heap and is O((V + E) log V) in the typical sparse-graph model, plus path-key comparisons for deterministic tie-breaking. A batch of R requests runs the route planner independently for each request and adds O(R log R) request ordering. This implementation favors transparent, reproducible planning over multi-vehicle global optimization.

## Main modules

- `empire/models.py`: domain validation and immutable values.
- `empire/engine.py`: Python graph and routing algorithm.
- `empire/scenario.py`: strict JSON loading, schema alignment, and byte/collection bounds.
- `empire/cli.py`: CLI and JSON serialization.
- `empire/store.py`: SQLite repository for validated scenario documents.
- `empire/api.py`: optional FastAPI web/API layer, validation boundary, and operations endpoints.
- `empire/server.py`: web server console entry point.
- `empire/static/`: packaged browser UI assets.
- `schemas/scenario.schema.json`: external scenario contract.
- `cpp/include/empire/routing_engine.hpp`: C++17 routing and batch-priority engine.
- `tests/` and `cpp/tests/`: Python and C++ verification.

## Extension points

A future integration may supply verified road-state and travel-time data through an adapter, but that adapter must define source authentication, timestamps, stale-data handling, access-control provenance, and safe fallback behavior. Any multi-vehicle optimization must model capacity and conflict constraints explicitly rather than assuming independent shortest paths are jointly optimal.


## Web application and persistence

The optional FastAPI layer exposes a local browser workspace and versioned JSON API while reusing the Python engine. `empire.store.ScenarioStore` persists validated scenario documents in SQLite using parameterized SQL, short-lived connections, a write-ahead log, a busy timeout, and an index on update time. The browser assets are packaged with the Python distribution and served without third-party client-side libraries. The web layer is optional; the base routing CLI and C++ library remain independent of FastAPI.

Scenario writes are validated by `engine_and_requests_from_dict()` before they reach the repository. API body writes require `Content-Length` and are limited to 6 MiB. Health and readiness endpoints are separate: readiness also performs a database query. When configured, a single bearer token protects scenario APIs; it is intended for a single trusted operator, not multi-user authorization. The default deployment binds the host port to loopback.
