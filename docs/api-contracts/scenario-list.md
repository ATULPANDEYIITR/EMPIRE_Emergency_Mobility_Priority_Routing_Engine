# Scenario collection API

## Endpoint

`GET /api/v1/scenarios` returns a bounded page of scenario metadata. It does not include full scenario JSON; use the detail endpoint for one scenario.

### Query parameters

| Parameter | Default | Allowed range | Description |
|---|---:|---:|---|
| `limit` | 50 | 1–100 | Maximum records to return |
| `offset` | 0 | 0 or higher | Number of records to skip |
| `q` | empty | 120 characters | Case-insensitive substring filter against scenario name |

The list uses deterministic ordering by most recently updated timestamp, then scenario ID. The `count` field is the total number of matches before pagination. `items` contains only the current page.

### Example

```http
GET /api/v1/scenarios?limit=20&offset=40&q=hospital
```

Example response:

```json
{
  "items": [],
  "count": 57,
  "limit": 20,
  "offset": 40,
  "query": "hospital"
}
```

The endpoint rejects limits above 100, negative offsets, non-integer values, and overly long search terms with the standard validation error envelope.

Search treats SQL wildcard characters as literal user text. Scenario names and query strings are bound as SQL parameters; request input is never interpolated into SQL source. Pagination is offset-based and intended for a single local operator, not a high-write multi-tenant data service.
