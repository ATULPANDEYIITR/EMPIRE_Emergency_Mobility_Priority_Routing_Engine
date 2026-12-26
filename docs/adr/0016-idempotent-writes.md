# ADR 0016: Idempotency for retried API writes

- Status: Proposed
- Date: 2026-12-26

## Context

A browser can retry a scenario create request after a network interruption even when the original transaction committed. Without idempotency support, the retry can create a duplicate scenario.

## Decision

Support an optional Idempotency-Key for selected write endpoints. Keys are scoped to the operation, validated for format and size, stored with a response digest and expiry, and reused only when the normalized request body matches. Reuse of a key with a different payload returns a conflict. Keys do not replace authentication or authorization.

## Consequences

The key record and protected resource mutation must be committed transactionally. Document retention and cleanup rules. Do not log the key value. Tests cover replay, payload mismatch, expiry, concurrent calls, and key scope.
