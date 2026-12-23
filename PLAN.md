# EMPIRE implementation plan

## Definition of done

- [x] Preserve the initial repository state before implementation. The backup branch preserves the starting commit.
- [x] Establish an offline emergency mobility routing scope and document the safety boundary.
- [x] Implement validated directed-graph shortest-path routing.
- [x] Exclude closed roads and roads that do not permit the requested vehicle class.
- [x] Order emergency requests consistently by severity and deterministic vehicle-class tie-breakers in Python and C++.
- [x] Preserve input order for exact priority ties and retain unroutable requests in batch results.
- [x] Represent unavailable route-time estimates explicitly in C++ and Python.
- [x] Provide a Python CLI and reusable C++17 engine/demo.
- [x] Add unit, integration, malformed-input, randomized reference, JSON Schema, and C++ tests.
- [x] Enforce bounded scenario reads, strict UTF-8, duplicate-key rejection, non-standard number rejection, and unknown-field rejection.
- [x] Publish a Draft 2020-12 scenario JSON Schema.
- [x] Document setup, usage, architecture, troubleshooting, deployment packaging, and safety limitations.
- [x] Add GitHub Actions CI, Python packaging, non-root Docker packaging, .env.example, and .gitignore.
- [x] Pin GitHub Actions to verified release commit SHAs and configure Dependabot for weekly GitHub Actions and pip updates.
- [x] Verify the complete CI matrix: Python 3.10, 3.11, 3.13; C++17 build/CTest/demo; Docker build/run; sample CLI.
- [ ] Perform a separate local fresh Git clone and manually run README commands. The execution environment could not resolve github.com; GitHub Actions did fresh checkout and verified the build/test/run flows.
- [ ] Create the requested backup and release tags. The backup-before-agent branch exists at the starting commit; tag creation is not exposed by the connected GitHub write interface.
- [ ] Deploy to a production/operational environment. No target infrastructure or approved credentials are configured.

## Prioritized milestones

1. **Routing correctness:** directed Dijkstra paths, access rules, closed roads, deterministic ties, batch priority. Completed.
2. **Input assurance:** bounded reads, strict JSON parsing, schema, semantic validation, reference-distance tests. Completed.
3. **Cross-language parity:** C++17 route and batch API, optional travel-time estimates, demo and tests. Completed.
4. **Delivery quality:** README/docs, Python packaging, pinned CI actions, Dependabot, Docker smoke tests. Completed and CI-verified.
5. **External operational readiness:** fresh local clone, tags, authoritative map/traffic adapter, formal agency approval, safety trials, and deployment. Pending external access and formal review.

## Design decisions

- Use an offline, user-supplied directed graph rather than inventing a map or depending on an unconfigured provider.
- Optimize estimated travel time with Dijkstra's algorithm because validated road costs are positive.
- Use `emergency_level * 100 + vehicle_tie_breaker` for deterministic urgency ordering. Severity is primary; vehicle class breaks ties.
- Keep route planning separate from dispatch execution, traffic-signal control, and road-capacity allocation.
- Keep Python runtime dependencies at zero. JSON Schema validation is a development/test dependency; production scenario parsing uses Python's standard library.
- Pin workflow actions to full commit SHAs and use Dependabot to propose reviewed updates.
