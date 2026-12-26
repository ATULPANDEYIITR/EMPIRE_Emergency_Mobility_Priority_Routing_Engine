# Changelog

All notable project changes are recorded here.

## [Unreleased]

### Added
- Added C++17 `plan_batch()` with Python-compatible emergency priority, stable tie ordering, request validation, and unroutable-request reporting.
- Expanded the C++ demo to show priority-ordered requests and route summaries.
- Added a Draft 2020-12 JSON Schema for scenario files and schema-validation tests.
- Added deterministic random-graph checks against an independent Floyd-Warshall reference.
- Added weekly Dependabot update checks for GitHub Actions and pip dependencies.

### Improved
- Aligned Python and C++ text normalization for identifiers, locations, and request vehicle classes.
- Added regression coverage for normalized duplicate identifiers and cross-language request normalization.
- Bounded scenario reads to 5 MiB even if a file changes while being read.
- Rejected invalid UTF-8, duplicate JSON keys, non-standard numeric constants, and unknown object properties.
- Represented unreachable C++ travel-time estimates as absent rather than zero.
- Reduced C++ batch-sort data movement by sorting request indices rather than copied request objects.
- Pinned workflow actions to verified full commit SHAs for reproducible CI dependencies.

## [1.0.0] - 2026-12-23

### Added
- Implemented deterministic, directed shortest-path routing in Python and C++17.
- Added closed-road handling and per-road vehicle access restrictions.
- Added emergency-severity batch ordering and explicit unreachable-route results in Python.
- Added validated JSON scenario loading and a sample emergency mobility scenario.
- Added Python unit/integration tests and CTest-based C++ tests.
- Added CMake, Python packaging, GitHub Actions CI, and a non-root Docker image.
- Documented architecture, safety boundaries, setup, configuration, and container usage.

### Scope
- The project is an offline simulator. It does not use live traffic, execute dispatch, or control road infrastructure.
