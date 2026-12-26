# EMPIRE local web application

## What it provides

The optional web application is a single-instance, local-first interface to the existing offline routing engine. It adds:

- A browser workspace for creating, editing, listing, and deleting named scenarios.
- SQLite persistence for scenario definitions.
- Route planning through the same Python domain model used by the CLI.
- Summary counts for total, planned, and unroutable requests.
- API liveness and database readiness endpoints.
- Optional bearer-token protection for scenario API operations.
- Request correlation IDs and a stable JSON error envelope.
- Bounded scenario pagination and name search.
- Optimistic scenario revision checks to detect stale browser edits.
- Minimal operational audit history and authenticated audit API.
- Versioned scenario JSON import/export and offline graph diagnostics.
- CSV route reports and database backup/integrity utilities.
- A static, dependency-free browser interface served by the application.

The web application does not provide user accounts, multi-tenant isolation, dispatch, live traffic, mapping-provider integration, GPS, road capacity reservation, or emergency communications.

## Install and run locally

Python 3.10 or newer is required.

```bash
python -m pip install -e ".[app,dev]"
```

Start the application on loopback (the default):

```bash
empire-web
```

Open http://127.0.0.1:8000. API documentation is at http://127.0.0.1:8000/api/docs.

To use a persistent database in a specific location:

```bash
# Linux/macOS
export EMPIRE_DB_PATH="$PWD/data/empire.sqlite3"
empire-web

# PowerShell
$env:EMPIRE_DB_PATH = "$PWD/data/empire.sqlite3"
empire-web
```

By default, the database path is `./data/empire.sqlite3`. The application creates the directory and schema when it starts. API write requests require `Content-Length` and are limited to 6 MiB.

## Browser workflow

1. Open the dashboard.
2. Select **Load example** to populate a synthetic road network, or paste a scenario that follows `schemas/scenario.schema.json`.
3. Give the scenario a name and select **Save scenario**.
4. Select the saved scenario in the left panel to reopen it.
5. Select **Save & plan routes** to calculate the routes.
6. Review planned and unroutable requests, urgency scores, and estimated time.
7. Delete scenarios that are no longer needed.

The example is synthetic training data. It is not a representation of a real city or road network.

## HTTP API

All endpoints are rooted at `/api/v1`.

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/v1/healthz` | Process liveness |
| GET | `/api/v1/readyz` | SQLite readiness |
| GET | `/api/v1/scenarios` | List saved scenarios |
| POST | `/api/v1/scenarios` | Validate and create scenario |
| GET | `/api/v1/scenarios/{id}` | Retrieve scenario |
| PUT | `/api/v1/scenarios/{id}` | Validate and replace scenario |
| DELETE | `/api/v1/scenarios/{id}` | Delete scenario |
| POST | `/api/v1/scenarios/{id}/plan` | Plan saved requests |
| POST | `/api/v1/scenarios/{id}/diagnostics` | Analyze supplied road-network structure |
| GET | `/api/v1/scenarios/{id}/export` | Export a versioned JSON scenario |
| POST | `/api/v1/scenarios/import` | Import and validate a new scenario |
| POST | `/api/v1/scenarios/{id}/plan.csv` | Download a CSV route report |
| GET | `/api/v1/audit` | List protected audit events |


The scenario list supports `limit` (1–100), `offset`, and case-insensitive `q` name filtering. Each scenario has a monotonically increasing `revision` value and an `ETag`. Include `expected_revision` in updates to detect stale writes; a conflict returns HTTP 409 and preserves the latest saved record.

Scenario creation accepts an optional `Idempotency-Key` header. Replaying the same key and payload returns the original created record. Reusing the key with different content returns HTTP 409. The key is scoped to the create endpoint and expires after 24 hours.

Create a scenario:

```bash
curl -X POST http://127.0.0.1:8000/api/v1/scenarios \
  -H "Content-Type: application/json" \
  -d '{"name":"Training drill","scenario":{"nodes":["A","B"],"roads":[{"id":"R1","source":"A","target":"B","travel_time_minutes":2}],"requests":[{"id":"AMB-1","origin":"A","destination":"B","vehicle_type":"ambulance","emergency_level":5}]}}'
```

When `EMPIRE_API_TOKEN` is configured, include `Authorization: Bearer <token>` for all scenario endpoints. Liveness/readiness remain unauthenticated for container health checks.

Plan a saved scenario:

```bash
curl -X POST http://127.0.0.1:8000/api/v1/scenarios/<scenario-id>/plan
```

Planning responses always include `live_traffic_used: false` and `dispatch_executed: false`.

## Persistence and backup

Scenario records are stored in SQLite. The database uses write-ahead logging and a five-second busy timeout. Back up the database while the application is stopped, or use SQLite's online backup API. Do not copy only the main database file while uncheckpointed WAL data may exist.

For example, stop the Compose service before a simple file copy:

```bash
docker compose stop
docker compose cp empire:/data/empire.sqlite3 ./empire-backup.sqlite3
docker compose start
```

Protect backups as operational data. Use synthetic scenarios during development and testing.


## Diagnostics, audit, and transfer

The browser workspace includes **Analyze network**, **Import JSON**, **Export CSV**, and **Audit history** controls. The diagnostics API reports connected components, isolated nodes, closed/restricted road counts, and request feasibility using only the supplied graph. It does not check physical road existence or live conditions.

Scenario export is versioned JSON. Import reuses strict UTF-8, duplicate-key, size, and domain validation and always creates a new scenario rather than silently overwriting an existing record. CSV route reports neutralize spreadsheet-formula-leading text fields.

Scenario create/update/delete and route-planning/report operations write minimal audit metadata. The protected `GET /api/v1/audit` endpoint returns paginated event records. Audit retention is not automated. Audit data is local operational metadata, not a tamper-evident record system.
