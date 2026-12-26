# ADR 0014: Optimistic concurrency for scenario edits

- Status: Accepted
- Date: 2026-12-26

## Context

Two browser tabs can load the same scenario and independently save changes. The current update operation silently overwrites whichever version was saved first.

## Decision

Add a monotonically increasing revision to each scenario. An update must carry the revision it was based on. The repository updates only when the stored revision matches; otherwise the API returns a conflict with the current revision. Delete may optionally require the same revision to prevent deleting a newer edit.

## Consequences

The UI must retain the server revision and explain conflicts without silently discarding the operator's editor contents. Revision values are concurrency tokens, not cryptographic proofs. Database migration and rollback tests are required before enabling the field for existing installations.
