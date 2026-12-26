# ADR 0015: Minimal operational audit events

- Status: Accepted
- Date: 2026-12-26

## Context

Scenario creation, edits, deletion, and route planning change or inspect the local workspace. Operators need a trace of these actions when diagnosing mistakes.

## Decision

Add an append-only audit event store containing event ID, UTC timestamp, request ID, event type, scenario ID where applicable, outcome, and minimal metadata. Do not copy scenario contents, personal data, bearer tokens, or request bodies into the audit log. Audit events are operational metadata, not a non-repudiation guarantee.

## Consequences

Write operations and audit insertion should share a transaction where possible. Read/plan event volume may be configurable. Define a retention and backup policy. Tests must prove tokens and scenario documents do not appear in audit records.
