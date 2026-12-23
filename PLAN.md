# EMPIRE implementation plan

## Definition of done

- [x] Preserve the initial repository state before implementation.
- [x] Establish a clear offline emergency mobility routing scope and safety boundary.
- [x] Implement a validated directed road graph and fastest feasible route algorithm.
- [x] Exclude closed roads and roads that do not permit the requested vehicle class.
- [x] Order batch requests by emergency level with deterministic tie-breaking.
- [x] Return structured outcomes for successful and unreachable requests.
- [x] Provide Python CLI and reusable C++17 engine/demo.
- [x] Add unit, integration, input-validation, and C++ tests.
- [x] Document input schema, setup, operation, architecture, and limitations.
- [x] Add CI, Python packaging metadata, and a non-root container build.
- [ ] Verify GitHub Actions completes successfully on the published commit.
- [ ] Perform a fresh Git clone build from README instructions (the execution environment cannot resolve github.com).
- [ ] Create the requested backup and release tags (the connected GitHub write interface does not expose tag creation).
- [ ] Deploy to an operational environment (none is configured or authorized in the repository).

## Prioritized milestones

1. **Core correctness:** validated graph, Dijkstra routing, road-state/access filters, deterministic results.
2. **Operational interface:** JSON scenario loader, CLI output, useful error codes, sample scenario.
3. **Parity and tests:** C++17 engine, independent tests in both languages, compiler warnings as errors.
4. **Delivery quality:** README, architecture/safety/deployment notes, changelog, CI and Docker packaging.
5. **External validation:** fresh clone, CI success, field-data validation, emergency-service review, and deployment only after appropriate authorization.

## Design decisions

- Use an offline, user-supplied directed graph rather than inventing a map or relying on an unconfigured external provider.
- Optimize estimated travel time with Dijkstra's algorithm because all validated road costs are positive.
- Treat emergency level as the primary batch priority; use vehicle class as a deterministic tie-breaker.
- Keep route planning separate from dispatch execution, traffic-signal control, and road-capacity allocation.
- Keep Python runtime dependencies at zero and provide a separate C++17 implementation for portability.
