# Scenario transfer

EMPIRE supports portable JSON transfer for synthetic or otherwise approved scenario documents.

## Export a saved scenario

`GET /api/v1/scenarios/{scenario_id}/export` returns a JSON attachment. The file contains only:
- Export schema version.
- Scenario display name.
- Validated scenario JSON.

It does not include SQLite IDs, database paths, timestamps, API tokens, audit records, or server configuration.

## Import a scenario

`POST /api/v1/scenarios/import` accepts the exported JSON bytes as the request body with `Content-Type: application/json`. A successful import creates a new scenario ID and does not overwrite an existing record.

## Validation

Imports are limited to 5 MiB and require:
- Strict UTF-8.
- Valid JSON without duplicate object keys or non-standard numeric constants.
- Export schema version 1.
- No unknown export-envelope fields.
- A scenario name containing 1–120 characters.
- Full routing scenario validation, including node, road, vehicle and request constraints.

The same validation rules apply when an operator creates a scenario manually. An export that was valid in an older version may require a deliberate versioned converter if the scenario contract changes.

## Security

Both routes use the normal scenario API bearer-token protection when configured. The import endpoint uses the existing API request-body cap as well as the transfer-specific 5 MiB cap. The application never trusts a caller-supplied filesystem path or filename.

Treat exported files as operational data. Do not include patient details, personal information, credentials, or unapproved incident records.
