# ADR 0011: Stable API error contract

- Status: Accepted
- Date: 2026-12-26

## Context

FastAPI currently emits framework-shaped validation errors and endpoint-specific detail strings. Clients need a predictable error envelope that distinguishes invalid input, missing resources, conflicts, authentication failures, limits, and internal errors without leaking tracebacks.

## Decision

Adopt a versioned JSON error envelope containing a stable machine-readable code, human-readable message, request ID, and optional field issues. Preserve correct HTTP status codes. Do not expose exception class names, SQL text, file paths, tokens, or stack traces in production responses.

## Consequences

Browser code can render actionable messages without parsing arbitrary framework text. Tests should assert both status and stable error code. Unexpected exceptions must be logged with a request ID and return a generic 500 response. Documentation must list public error codes and retry guidance.

## Rejected alternatives

Returning raw exception messages is rejected because they are unstable and may disclose operational details. Returning HTTP 200 with an error object is rejected because it breaks HTTP semantics.
