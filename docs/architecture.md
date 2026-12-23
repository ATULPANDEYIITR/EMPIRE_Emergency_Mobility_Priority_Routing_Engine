# Architecture

## Scope
EMPIRE is a deterministic offline route planner over a supplied directed graph. Python provides JSON input and batch request handling. C++17 provides a reusable graph-routing header and demonstration executable. Neither implementation accesses external mapping or traffic systems.

## Processing flow

1. **Scenario input:** `empire.scenario` reads a bounded UTF-8 JSON file and validates its top-level arrays, identifiers, road costs, request fields, and list-size limits.
2. **Domain model:** immutable `RoadSegment` and `RouteRequest` values keep identifiers, vehicle classes, road state, and emergency levels valid before planning starts.
3. **Graph construction:** `EmergencyRoutingEngine` stores outgoing directed links and orders them consistently for deterministic processing.
4. **Route calculation:** Dijkstra's algorithm minimizes the sum of positive estimated travel-time costs. Closed links and links that do not permit the requested vehicle type are skipped. Equal-cost alternatives use the lexicographically smallest road-ID sequence.
5. **Batch ordering:** requests are ordered by emergency level descending, vehicle-class tie-breaker descending, then original input order. Each request is planned independently; the batch does not reserve road capacity.
6. **Output:** the CLI emits JSON containing the route, cost, priority, status, and explicit flags indicating that live traffic and dispatch execution are not used.

## Complexity

For a graph with V locations and E roads, each route calculation uses a binary heap and is O((V + E) log V) in the typical sparse-graph model, plus path-key comparisons for deterministic tie-breaking. A batch of R requests runs the route planner independently for each request. This implementation favors transparent, reproducible planning over multi-vehicle global optimization.

## Main modules

- `empire/models.py`: domain validation and immutable values.
- `empire/engine.py`: Python graph and routing algorithm.
- `empire/scenario.py`: JSON schema conversion and size bounds.
- `empire/cli.py`: CLI and JSON serialization.
- `cpp/include/empire/routing_engine.hpp`: C++17 engine.
- `tests/` and `cpp/tests/`: Python and C++ verification.

## Extension points

A future integration may supply verified road-state and travel-time data through an adapter, but that adapter must define source authentication, timestamps, stale-data handling, access-control provenance, and safe fallback behavior. Any multi-vehicle optimization must model capacity and conflict constraints explicitly rather than assuming independent shortest paths are jointly optimal.
