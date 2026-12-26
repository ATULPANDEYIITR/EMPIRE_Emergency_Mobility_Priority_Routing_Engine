# ADR 0019: Local API abuse and resource limits

- Status: Proposed
- Date: 2026-12-26

## Context

A localhost-only API can still be exhausted accidentally by repeated route-planning requests, unusually large scenario submissions, or a browser loop.

## Decision

Keep hard request-size and scenario-collection limits. Add configurable, process-local request quotas only as a protective guard for a single-process deployment. In-memory limits are not distributed controls and reset on restart. Multi-worker deployments must enforce quotas at a trusted reverse proxy or gateway.

## Consequences

Return HTTP 429 with Retry-After when a quota is exceeded. Never change routing outcomes due to a quota; reject excess requests explicitly. Test deterministic window boundaries with an injected clock rather than sleeping.
