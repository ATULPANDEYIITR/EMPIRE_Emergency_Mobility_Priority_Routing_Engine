# Developer guide

## Development environment

- Python 3.10 or newer for the routing core and web application.
- CMake 3.20 or newer and a C++17 compiler for the C++ library/tests.
- Node.js is needed only for the frontend JavaScript syntax check.
- Docker Engine with the Compose plugin is optional for container development.

Install the application and development tools from the repository root:

```bash
python -m pip install -e ".[app,dev]"
```

The routing CLI remains usable without the optional application dependencies:

```bash
python -m pip install -e .
python main.py --scenario examples/lucknow_demo.json
```

## Run the application locally

```bash
empire-web --host 127.0.0.1 --port 8000
```

Or run the module directly:

```bash
python -m empire.server --host 127.0.0.1 --port 8000
```

PowerShell:

```powershell
py -m pip install -e ".[app,dev]"
$env:EMPIRE_DB_PATH = Join-Path $PWD "data\empire.sqlite3"
py -m empire.server --host 127.0.0.1 --port 8000
```

The browser application is available at http://127.0.0.1:8000. API documentation is at http://127.0.0.1:8000/api/docs.

## Test and quality checks

```bash
python -m unittest discover -s tests -v
ruff check empire tests scripts main.py
python -m compileall -q empire tests scripts main.py
node --check empire/static/app.js
```

C++ checks:

```bash
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=ON
cmake --build build --parallel
ctest --test-dir build --output-on-failure
./build/empire_demo
```

Container checks:

```bash
docker compose config --quiet
docker compose up --build -d
docker compose ps
curl --fail http://127.0.0.1:8000/api/v1/readyz
```

CI runs Python on versions 3.10, 3.11, 3.12, and 3.13; lints and compiles Python; checks frontend JavaScript syntax; builds/tests C++17; validates Compose; and runs CLI/web container smoke tests.

## Code layout and ownership

| Component | Responsibility |
|---|---|
| `empire/models.py` | Validated domain values and vehicle priority |
| `empire/engine.py` | Python Dijkstra routing and batch planning |
| `empire/scenario.py` | Bounded strict JSON parsing and scenario construction |
| `empire/cli.py` | Offline command-line interface |
| `empire/store.py` | SQLite scenario persistence |
| `empire/api.py` | FastAPI endpoints, validation, security boundary |
| `empire/server.py` | Web server console entry point |
| `empire/static/` | Browser interface assets |
| `cpp/include/empire/routing_engine.hpp` | C++17 routing API |
| `schemas/scenario.schema.json` | External scenario contract |
| `tests/`, `cpp/tests/` | Python and C++ regression coverage |

Keep the routing core independent of FastAPI and database concerns. Route calculations should be testable directly from domain values and should not depend on HTTP requests or storage.

## Changing the scenario contract

When changing scenario fields or semantics:

1. Update `schemas/scenario.schema.json`.
2. Update parsing and validation in `empire/scenario.py` and domain constraints in `empire/models.py`.
3. Keep Python and C++ routing behavior aligned where a field affects both engines.
4. Add positive, negative, and boundary tests.
5. Update the sample scenario and relevant documentation.
6. Record user-visible changes in `CHANGELOG.md`.

Avoid silently accepting unknown fields or defaulting invalid route data to plausible values.

## Database changes

The current schema and migration limitation are described in [database.md](database.md). There is no migration framework yet. Any persistent schema change must include an explicit, tested migration plan before it is released to an installation with saved scenarios.

## Security and deployment boundaries

The web app is a local-first, single-operator tool. The default Compose port is bound to loopback. The optional bearer token is a shared credential, not individual identity or RBAC. Do not expose the service to a shared network or public internet without TLS termination, secret management, ingress restrictions, monitoring, backups, and a security review. See [security.md](security.md) and [deployment.md](deployment.md).

No live traffic, GPS, dispatch, signal control, vehicle-capacity coordination, or field validation is implemented. Do not represent the application as an emergency dispatch or navigation authority.
