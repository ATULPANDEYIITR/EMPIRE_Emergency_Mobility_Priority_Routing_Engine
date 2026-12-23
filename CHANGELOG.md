# Changelog

All notable project changes are recorded here.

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
