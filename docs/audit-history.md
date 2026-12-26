# Operational audit history

## Purpose

The optional web application records a minimal history of scenario changes and route-planning actions. Audit events support local troubleshooting and operator accountability within a single-instance installation. They are not a cryptographic non-repudiation system and do not replace enterprise audit infrastructure.

## Recorded events

| Event | When recorded | Safe metadata |
|---|---|---|
| `scenario.created` | Scenario creation transaction commits | Scenario name |
| `scenario.updated` | Scenario update transaction commits | Scenario name |
| `scenario.deleted` | Scenario deletion transaction commits | None |
| `route.planned` | Route planning finishes | Request count, planned count, unroutable count |

Scenario create/update/delete events are inserted in the same SQLite transaction as the scenario mutation. A failed audit insert rolls back the corresponding mutation. Route planning is read-only against the scenario table; its audit event is recorded after the calculation completes.

## API

`GET /api/v1/audit` requires the configured bearer token when authentication is enabled.

Parameters:

- `limit`: 1–100, default 50.
- `offset`: non-negative integer, default 0.
- `scenario_id`: optional scenario identifier filter.

The response includes `items`, total `count`, `limit`, `offset`, and the selected scenario filter.

## Privacy controls

- Event metadata uses an explicit key allow-list.
- Metadata is limited to 4 KiB.
- Request bodies, scenario JSON, authorization headers, passwords, API tokens, and local file paths are not copied into audit records.
- Request IDs are correlation identifiers, not user identities.
- Audit history is stored in the same SQLite database and therefore shares its backup, access-control, and at-rest encryption requirements.

## Retention and limitations

The current release does not automatically delete old audit events. Administrators should include audit rows in database backups and define an organization-approved retention period before storing real operational metadata. Anyone with filesystem write access to the SQLite file can alter it; the application does not provide a tamper-evident external log sink.

For multiple operators or remote installations, add individual identities, role-based authorization, remote centralized log delivery, retention controls, and an independent security review before treating the audit history as an organizational control.
