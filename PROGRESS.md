# EMPIRE progress

Updated: 2026-12-23

## Starting state and access

- Default branch: `main`.
- Starting commit: `5a36db6e12db75c52764cded117413078cf56c75` (Initialize project structure).
- The initial repository contained five root files. Python and C++ entry points only printed initialization messages; there was no routing logic, test suite, workflow, deployment target, issue, pull request, or release.
- The connected GitHub account was confirmed to have admin and push permission. The main branch was unprotected when checked.
- All pushes used normal fast-forward ref updates with an expected prior SHA. No force-push was used.
- The `backup-before-agent` branch was created and verified at the starting commit. The requested tag could not be created because the available GitHub write interface has no tag-creation action.

## Current implementation

- Offline emergency mobility route planner using Dijkstra's algorithm on a directed, user-supplied road graph.
- Python domain models, route planning, urgency-ordered batch requests, JSON CLI, and structured planned/unroutable output.
- C++17 routing header, `plan_batch()` API with priority parity, optional travel-time estimates, sample/demo executable, CMake configuration, and CTest suite.
- Closed-road filtering and per-vehicle road access controls for ambulance, fire, police, rescue, and other vehicles.
- Shared priority score: `emergency_level * 100 + vehicle_tie_breaker`, with severity primary, deterministic vehicle tie-break, and stable input order for exact ties.
- Scenario loader enforces the 5 MiB read cap during the read, strict UTF-8, duplicate-key rejection, non-standard numeric rejection, unknown-field rejection, semantic endpoint/identifier checks, and collection limits.
- Draft 2020-12 JSON Schema at `schemas/scenario.schema.json`.
- Deterministic randomized shortest-path cross-checks against Floyd-Warshall.
- README, PLAN, PROGRESS, CHANGELOG, SECURITY, architecture, safety, deployment, Python packaging, CI, Dockerfile, `.env.example`, `.gitignore`, `.dockerignore`, and Dependabot configuration.

## Second refinement commits

- `804402cb9c32c2d1c4405e6cdc9bd4a08c36519c` - `feat: add C++ emergency priority batch planning`.
- `0ed97088b4f85fa2bf5b18f76e04bcb852869e14` - `feat: harden scenario validation and publish schema`.
- `0aad524af18014d368ae3dd255b4bea1935aaf2e` - `fix: represent unavailable route estimates explicitly`.
- `08972be2f51ce537a2cad5c79c701549ff03a1f3` - `perf: sort C++ request indices without copying payloads`.
- `c67f1ecc1a0fa61ecc5e5062169d33739e6f4a30` - temporary Ruff diagnostic workflow commit; diagnostic step was removed afterward.
- `fa782c3ded86c26cede2a7d83684b8a203cec9b1` - `test: update detour estimate assertion for optional result`.
- `b2a57bf4ade7ffec7f11998258b618e509ed1f00` - `style: fix schema test imports and restore CI lint`.
- `c75dcb62fa0b37c9b9a81122e872ee917308e995` - `ci: pin GitHub Actions to verified release commits`.

## Verification results

### Python

- 25 unittest cases pass.
- Test coverage includes malformed JSON, duplicate keys, NaN rejection, invalid UTF-8, oversize files, unknown fields, JSON Schema acceptance/rejection, urgency ordering, and deterministic random-graph shortest-path comparisons to Floyd-Warshall.
- Ruff, compileall, package installation, and sample CLI execution passed on Python 3.10, 3.11, and 3.13 in GitHub Actions.

### C++17

- CMake configure and build passed with `-Wall -Wextra -Wpedantic -Werror` (or `/W4 /WX` on MSVC).
- CTest passed.
- The C++ demo executed.
- Tests cover fastest route, closed-road and vehicle access restrictions, deterministic ties, same-node zero estimates, no estimate for unreachable results, stable batch urgency order, duplicate IDs, and invalid requests.

### Container and CI

- Docker image build passed.
- Docker sample scenario execution passed.
- Final run on the current documented state: run #15, ID `51232332162`, commit `ea0af1bed870fd65b15890f305ac6e48464ec3f5`, conclusion `success`.
- The preceding run #14 also passed after the workflow action pins were introduced. Run #15 re-verified Python 3.10/3.11/3.13, C++17, and Docker on the Dependabot/documentation commit.
- `actions/checkout` is pinned to verified release commit `3d3c42e5aac5ba805825da76410c181273ba90b1` (v7.0.1). `actions/setup-python` is pinned to verified release commit `6d4fd22b20465ccc0f7354476588e8df7c9ca0e0` (v7.1.0).

## Remaining constraints

- The container environment could not resolve `github.com`, so a separate local clone and manual README-only walkthrough could not be performed. GitHub Actions did fresh checkouts of the published commits and completed the configured install/build/test/demo flows.
- The `backup-before-agent` branch preserves the original start commit, but the specifically requested backup tag and release tag were not created because tag creation is not exposed by the connected GitHub write interface.
- No production service, infrastructure definition, deployment target, or approved deployment credentials existed. Docker packaging is verified, but no hosted deployment or live endpoint is claimed.
- EMPIRE remains an offline simulator. It has no live traffic, map ingestion, GPS, dispatch, signal-control, vehicle-capacity, authentication, or field validation. It must not be treated as an emergency dispatch or navigation authority.

## Next steps

1. Use Dependabot proposals to keep pinned actions and Python development dependencies current; review/merge updates through normal checks.
2. Obtain an environment with GitHub clone access if a separate local clone/README walkthrough is required.
3. Create backup and release tags through a Git-capable or tag-capable integration when available.
4. Integrate authoritative, licensed road data only after agency review, data-freshness controls, security/privacy review, and supervised field validation.
5. Deploy only into an approved environment after operational safety validation.
