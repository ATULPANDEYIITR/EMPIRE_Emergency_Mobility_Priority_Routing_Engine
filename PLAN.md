# EMPIRE implementation plan

## Definition of done

- [x] Preserve the initial repository state before implementation. A backup branch preserves the starting commit.
- [x] Establish an offline emergency mobility routing scope and document the safety boundary.
- [x] Implement a validated directed road graph and fastest feasible route algorithm.
- [x] Exclude closed roads and roads that do not permit the requested vehicle class.
- [x] Order batch requests by emergency level with deterministic tie-breaking.
- [x] Return structured outcomes for successful and unreachable requests.
- [x] Provide a Python CLI and reusable C++17 engine/demo.
- [x] Add unit, integration, input-validation, and C++ tests.
- [x] Document input schema, setup, operation, architecture, troubleshooting, and limitations.
- [x] Add CI, Python packaging metadata, a non-root container image, and .env.example/.gitignore.
- [x] Verify GitHub Actions on the published code and CI commit: Python 3.10, 3.11, 3.13; C++17; Docker build/run; CLI demos.
- [ ] Perform a separate local fresh Git clone and manually execute every README command. Local DNS resolution for github.com is unavailable; GitHub Actions did perform a fresh checkout of the exact published commits and its builds/tests/demos passed.
- [ ] Create backup-before-agent and release tags. The backup branch exists at the initial commit; the connected GitHub write interface does not expose tag creation.
- [ ] Deploy to an operational environment. No production service, infrastructure, or authorized credentials are configured.

## Prioritized milestones

1. **Core correctness:** validated graph, Dijkstra routing, road-state/access filters, deterministic results. Completed.
2. **Operational interface:** JSON scenario loader, CLI output, useful error codes, sample scenario. Completed.
3. **Parity and tests:** C++17 engine, Python/C++ verification, compiler warnings as errors. Completed.
4. **Delivery quality:** README, architecture/safety/deployment notes, changelog, CI, Docker packaging. Completed and CI-verified.
5. **External validation:** manual local clone, release tags, authoritative road-data validation, emergency-service review, operational deployment. Pending external access and formal approval.

## Design decisions

- Use an offline, user-supplied directed graph rather than inventing a map or relying on an unconfigured external provider.
- Optimize estimated travel time with Dijkstra's algorithm because all validated road costs are positive.
- Treat emergency level as the primary batch priority; use vehicle class as a deterministic tie-breaker.
- Keep route planning separate from dispatch execution, traffic-signal control, and road-capacity allocation.
- Keep Python runtime dependencies at zero and provide a separate C++17 implementation for portability.
