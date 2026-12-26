# EMPIRE implementation plan

## Definition of done

### Routing engine
- [x] Preserve the initial repository state before implementation. The `backup-before-agent` branch preserves the starting commit.
- [x] Establish an offline emergency mobility routing scope and document the safety boundary.
- [x] Implement validated directed-graph shortest-path routing.
- [x] Exclude closed roads and roads that do not permit the requested vehicle class.
- [x] Order emergency requests consistently by severity and deterministic vehicle-class tie-breakers in Python and C++.
- [x] Preserve input order for exact priority ties and retain unroutable requests in batch results.
- [x] Represent unavailable route-time estimates explicitly in C++ and Python.
- [x] Provide a Python CLI and reusable C++17 engine/demo.
- [x] Enforce bounded scenario reads, strict UTF-8, duplicate-key rejection, non-standard number rejection, and unknown-field rejection.
- [x] Publish a Draft 2020-12 scenario JSON Schema.
- [x] Add unit, integration, malformed-input, randomized reference, JSON Schema, and C++ tests.

### Local application and deployment
- [x] Keep FastAPI optional so the routing CLI/core remain independent of web dependencies.
- [x] Add a responsive browser interface to create, edit, list, delete, and plan named scenarios.
- [x] Persist validated scenarios in SQLite with parameterized queries, WAL, a busy timeout, and an update-time index.
- [x] Add versioned scenario APIs, liveness/readiness endpoints, and generated API documentation.
- [x] Add optional bearer-token protection, Host validation, security headers, API body-size limits, and documented security boundaries.
- [x] Package a non-root web container and local-only Docker Compose profile with persistent storage and a health check.
- [x] Add immutable settings, safe request IDs, stable API errors, pagination/search, optimistic revisions, and idempotent scenario creation.
- [x] Add versioned SQLite migrations, transactional audit history, strict scenario import/export, offline network diagnostics, and CSV reporting.
- [x] Add integrity checks, online database backups, explicit retention cleanup, and operator runbooks.
- [x] Add CLI validation/diagnostics/CSV modes and browser workflows for diagnostics, JSON import, CSV export, and audit history.
- [x] Add an optional process-local API quota with deterministic unit tests and a disabled-by-default configuration.
- [x] Add API, persistence, authentication, validation, static-asset, and container smoke tests.
- [x] Add developer, database, application, security, architecture, and deployment documentation.

### Delivery and verification
- [x] Add GitHub Actions CI, Python packaging, non-root CLI/web Docker images, `.env.example`, and Git/Docker ignore rules.
- [x] Pin GitHub Actions to verified full commit SHAs and configure Dependabot for GitHub Actions, pip, and Docker updates.
- [ ] Verify the final 100-commit branch on Python 3.10, 3.11, 3.12, and 3.13; Ruff; compileall; frontend JavaScript syntax; C++17 build/CTest/demo; Compose configuration; and both container smoke tests. The previous verified implementation runs passed; the expanded 100-commit head still requires a new full CI run.
- [ ] Perform a separate local fresh Git clone and manually run README commands. The execution environment could not resolve github.com; GitHub Actions performed fresh checkouts and verified the documented install/build/test/run flows.
- [ ] Create the requested backup and release tags. The backup branch exists at the starting commit; tag creation is not exposed by the connected GitHub write interface.
- [ ] Deploy to a hosted or production/operational environment. No target infrastructure or approved deployment credentials are configured.

## Prioritized milestones

1. **Routing correctness:** directed Dijkstra paths, access rules, closed roads, deterministic ties, batch priority. Completed.
2. **Input assurance:** bounded reads, strict JSON parsing, schema, semantic validation, reference-distance tests. Completed.
3. **Cross-language parity:** C++17 route and batch API, optional travel-time estimates, input normalization parity, tests. Completed.
4. **Local application:** browser workspace, scenario CRUD, SQLite persistence, APIs, optional token, responsive frontend. Completed.
5. **Local deployment profile:** non-root web container, Compose hardening, health/readiness checks, backup guidance, HTTP smoke test. Completed and CI-verified.
6. **Engineering expansion:** configuration boundaries, stable API errors, request correlation, scenario pagination, concurrency, audit history, idempotency, transfer, diagnostics, reporting, migrations, database maintenance, cleanup, and optional request quotas. Implemented in a 100-commit PR history; full CI on the final head is pending.
7. **External operational readiness:** hosted target, TLS/identity/monitoring, authoritative road/traffic data, formal agency approval, safety trials, and production deployment. Pending external access and formal review.

## Design decisions

- Use an offline, user-supplied directed graph rather than inventing a map or depending on an unconfigured provider.
- Optimize estimated travel time with Dijkstra's algorithm because validated road costs are positive.
- Use `emergency_level * 100 + vehicle_tie_breaker` for deterministic urgency ordering. Severity is primary; vehicle class breaks ties.
- Keep route planning separate from dispatch execution, traffic-signal control, and road-capacity allocation.
- Keep the Python routing core free of third-party runtime dependencies. FastAPI/SQLite support is installed through the optional `app` extra.
- Use SQLite for a single-instance local application. Persistent schema changes require explicit migrations before upgrading an installation.
- Bind Docker Compose to host loopback by default. Remote deployment requires TLS termination, secret management, network controls, monitoring, and security review.
- Treat all route estimates as offline planning results until authoritative data quality and field safety are independently established.
- Pin workflow actions to full commit SHAs and use Dependabot to propose reviewed updates.
