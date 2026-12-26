# ADR 0012: Request correlation identifiers

- Status: Accepted
- Date: 2026-12-26

## Context

Local operators need to connect a browser error, API response, and server log entry. Current responses do not carry a stable request reference.

## Decision

Accept a valid client request identifier only within a bounded, conservative character set and length. Otherwise generate a cryptographically random identifier. Return the identifier in a response header and error envelope. Use it in structured log records. Never interpret the identifier as identity or authorization.

## Consequences

Support requests can reference a single identifier. Client-provided values must be sanitized and bounded to avoid log injection. Request identifiers are not secret and should not contain personal information. Tests cover empty, malformed, oversized, and valid identifiers.
