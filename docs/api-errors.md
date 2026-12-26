# API error contract

The API uses normal HTTP status codes for success and failure. The error module defines the stable public error codes and payload shape planned for the next API handler integration.

## Target envelope

```json
{
  "error": {
    "code": "validation_failed",
    "message": "The scenario is invalid.",
    "request_id": "a1b2c3",
    "issues": [
      {
        "field": "roads[0].id",
        "code": "required",
        "message": "Road id is required."
      }
    ]
  }
}
```

The `issues` array is omitted when there are no safe field-level details. It must never contain tracebacks, SQL statements, local paths, raw request bodies, bearer tokens, or environment values.

## Public status codes

| HTTP status | Public code |
|---:|---|
| 400 | `bad_request` |
| 401 | `unauthorized` |
| 403 | `forbidden` |
| 404 | `not_found` |
| 405 | `method_not_allowed` |
| 409 | `conflict` |
| 411 | `content_length_required` |
| 413 | `payload_too_large` |
| 422 | `validation_failed` |
| 429 | `rate_limited` |
| 500 | `internal_error` |
| 503 | `service_unavailable` |

Request identifiers are correlation values only. They are not credentials and do not confer access.
