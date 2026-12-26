# EMPIRE progress

Updated: 2026-12-26

## Repository and delivery state

- Default branch: `main`; the baseline for this development series is `3e279793dfc0e70186fc3b067b9255ca7548c572`.
- Original starting commit: `5a36db6e12db75c52764cded117413078cf56c75` (Initialize project structure).
- `backup-before-agent` remains at the original starting commit and has not been modified.
- Development branch: `agent/cross-language-consistency-hardening`.
- Pull request: [#1 - Build EMPIRE local web application and deployment stack](https://github.com/ATULPANDEYIITR/EMPIRE_Emergency_Mobility_Priority_Routing_Engine/pull/1). It is open, ready for review, and not merged.
- The original `main` branch has not been modified. Pushes used normal fast-forward ref updates with expected prior SHAs; no force-push or destructive branch operation was used.
- GitHub permissions allowed branch and pull-request updates. The main branch was not protected when inspected.

## Product implementation

### Routing core

- Offline emergency mobility route planner using Dijkstra's algorithm on a directed, user-supplied road graph.
- Python domain models, route planning, urgency-ordered batch requests, JSON CLI, and structured planned/unroutable output.
- C++17 routing header, `plan_batch()` API with priority parity, optional travel-time estimates, sample/demo executable, CMake configuration, and CTest suite.
- Closed-road filtering and per-vehicle road access controls for ambulance, fire, police, rescue, and other vehicles.
- Shared priority score: `emergency_level * 100 + vehicle_tie_breaker`, with severity primary, deterministic vehicle tie-break, and stable input order for exact ties.
- Python and C++ normalize input whitespace and request vehicle classes consistently. Duplicate IDs created by normalization are rejected.
- Scenario loader enforces a 5 MiB read cap during the read, strict UTF-8, duplicate-key rejection, non-standard numeric rejection, unknown-field rejection, semantic endpoint/identifier checks, and collection limits.
- Draft 2020-12 JSON Schema at `schemas/scenario.schema.json`.
- Deterministic randomized shortest-path cross-checks against Floyd-Warshall.

### Local browser application and API

- Optional FastAPI application; the base routing CLI and C++ library remain independent of web dependencies.
- Responsive browser workspace for creating, editing, listing, deleting, and planning named scenarios.
- SQLite persistence for validated scenario documents, parameterized SQL, WAL, a five-second busy timeout, an update-time index, and short-lived connections.
- Versioned API for scenario CRUD and route planning, with liveness and database-readiness endpoints.
- Optional shared bearer token (minimum 32 characters), TrustedHost validation, security response headers, no-store API responses, and 6 MiB API write-body limits.
- Same-origin browser requests and DOM text nodes for server-supplied labels/results.
- Database files are not encrypted. POSIX file permissions are applied where supported; these are not a substitute for host/volume encryption.
- The app does not provide accounts/RBAC, rate limiting, audit-event retention, multi-tenant isolation, TLS termination, live traffic, GPS, dispatch, or field validation.

### Deployment

- Existing offline CLI Docker image is preserved.
- Added a separate non-root web image and Docker Compose service.
- Compose publishes only on `127.0.0.1` by default and uses a persistent named data volume.
- Compose profile uses a read-only root filesystem, dropped capabilities, `no-new-privileges`, a temporary filesystem for `/tmp`, and process/memory limits.
- Docker health check uses the database readiness endpoint.
- Added `.env.example`, local data/secret ignores, and Docker build-context exclusions for environment files and SQLite data.
- Documented local install, PowerShell commands, API usage, database schema, backup/restore, security, and remote deployment requirements.

## Development commits

The implementation branch contains these six commits:

- `f5e9ef876190e4bfe7c7e818b3a52049c9b5880a` - `fix: align Python and C++ input normalization`.
- `07c26e48a99684facd620499fefabd96e3f0e8c1` - `feat: add deployable local web application`.
- `5669463bb6a6809c6787fe39e219835591ab1705` - `fix: harden API write limits and correct UI semantics`.
- `f55d3b6f7a628ff7df8befc44ad578369b7f9b8e` - `test: validate web request bounds and container configuration`.
- `21b897612f5f3d1bc1edce76d68e2ba2f5ce1858` - `style: commit Ruff import formatting`.
- `393f39b89588e9b926d9026c8886bbd03168369c` - `build: use supported Starlette test client transport`.

## Verification results

### Python and browser assets

- 38 Python unittest cases pass on Python 3.10, 3.11, 3.12, and 3.13.
- Ruff lint, Python compileall, frontend JavaScript syntax check, and sample CLI execution passed in CI.
- Tests cover route correctness, scenario validation, persistence across app instances, CRUD endpoints, planning output and safety flags, authentication, Host checks, body-size limits, readiness, and static asset delivery.
- Python 3.11+ uses HTTPX2 with the current Starlette test client. Python 3.10 retains HTTPX compatibility. The current dependency marker was validated in run #22.

### C++17

- CMake configure and build passed with `-Wall -Wextra -Wpedantic -Werror` (or `/W4 /WX` on MSVC).
- CTest passed, and the C++ demo executed.
- Tests cover fastest route, closed-road and vehicle access restrictions, deterministic ties, same-node zero estimates, absent estimates for unreachable results, stable batch urgency order, duplicate IDs, and invalid requests.

### Containers and CI

- GitHub Actions runs #20, #21, and #22 all completed successfully with six successful jobs each.
- Run #20, ID `51912986714`, verified the 38-test suite across Python 3.10–3.13, C++17, CLI container, Docker Compose configuration, web image build, readiness, and authenticated web API smoke test.
- Run #21, ID `51913052359`, verified committed import formatting without an autofix step and passed all six CI jobs.
- Run #22, ID `51913136303`, verified the final test-client dependency markers and passed all six CI jobs, including C++17 and Docker/web smoke.
- The container smoke test confirmed that the app serves its dashboard, becomes database-ready, creates a scenario, plans a route, and rejects scenario API access without the configured bearer token.
- `actions/checkout` is pinned to verified release commit `3d3c42e5aac5ba805825da76410c181273ba90b1` (v7.0.1). `actions/setup-python` is pinned to verified release commit `6d4fd22b20465ccc0f7354476588e8df7c9ca0e0` (v7.1.0).

## Security and operational boundaries

- Docker Compose is a local single-operator deployment, not a hosted internet-facing service.
- Remote use requires a TLS reverse proxy, managed secrets, accepted hostnames, ingress restrictions, monitoring, backup/restore procedures, and security review.
- The shared bearer token is not user identity or RBAC. Rate limiting, audit events, multi-tenant separation, at-rest encryption, and TLS termination are not implemented by the app.
- EMPIRE remains an offline simulator. It has no live traffic, map ingestion, GPS, dispatch, signal control, vehicle-capacity optimization, or operational field validation. It must not be used as an emergency dispatch or navigation authority.

## Remaining constraints and next steps

1. A separate local Git clone and manual README walkthrough were not performed because the connected execution container could not resolve github.com. GitHub Actions performed fresh checkouts and validated the documented builds/tests/runs.
2. No hosted domain, cloud account, infrastructure target, or deployment credential was provided. Docker Compose is tested as a local deployment profile; no hosted service or production emergency-service deployment is claimed.
3. Backup/release tags were not created because the connected GitHub write interface does not expose tag creation.
4. Add a migration framework before introducing persistent schema changes beyond the current single-table schema.
5. Add individual user identity/RBAC, rate limiting, audit retention, and host-level monitoring before any multi-user remote deployment.
6. Integrate authoritative, licensed road data only after agency review, freshness controls, route legality verification, privacy/security review, and supervised field validation.
