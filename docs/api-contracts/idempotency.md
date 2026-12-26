# Idempotent scenario creation

## Endpoint

`POST /api/v1/scenarios` accepts an optional `Idempotency-Key` header. Existing clients may continue to omit it.

Example:

```http
POST /api/v1/scenarios
Idempotency-Key: training-drill-create-01
Content-Type: application/json
```

## Behavior

- The key is scoped to scenario creation API version 1.
- Keys must contain 1–128 ASCII letters, digits, dots, underscores, colons, or hyphens.
- The application stores a SHA-256 digest of the normalized name and canonical scenario JSON.
- The key, digest, and original response are committed in the same SQLite transaction as the scenario and its audit event.
- A retry with the same key and same payload returns the original response and sets `Idempotency-Replayed: true`.
- The first successful request sets `Idempotency-Replayed: false`.
- Reusing a key with a different payload returns HTTP 409 with the stable `conflict` error code.
- Keys expire after 24 hours. Expired rows are removed opportunistically when a new keyed create request arrives.
- The key is not returned in the response and is not written to audit metadata.

The database stores the response snapshot for replay. Deleting the created scenario later does not change the original idempotent create response during the key's retention window. A client that needs the current scenario state should use the scenario detail endpoint.

## Scope and limitations

Idempotency is only implemented for scenario creation. It does not make route planning, scenario updates, imports, or deletes idempotent. The registry is stored in the same SQLite instance and is safe for the application's single-instance local deployment. A future multi-instance service would need a shared transactional database and deployment-level coordination.

Use a new key for each logical create operation. Do not use credentials or personal data as key values.
