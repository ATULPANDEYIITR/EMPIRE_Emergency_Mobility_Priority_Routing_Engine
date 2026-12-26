# ADR 0020: Optional process-local API quotas

- Status: Accepted
- Date: 2026-12-26

## Context

A localhost-only API can still be exhausted accidentally by a browser loop or repeated route-planning and audit requests. Hard request-body limits are necessary but do not bound request frequency.

## Decision

Add an optional process-local sliding-window limiter for scenario and audit APIs. The default request limit is zero (disabled). Operators may configure a per-client request count and window duration. The key is derived from the socket peer address; forwarded headers are not trusted. Health and readiness endpoints remain outside the quota.

## Consequences

Excess requests receive HTTP 429 and a Retry-After header. The limiter uses an injected monotonic clock for deterministic tests and a bounded in-memory client registry. It resets on restart and is not coordinated across multiple workers. Multi-process or remote deployments must enforce quotas at a trusted reverse proxy or API gateway.

## Rejected alternatives

A Redis dependency or distributed quota service is not justified for the default single-operator local application. Trusting arbitrary X-Forwarded-For headers would allow clients to choose their quota key and is not enabled.
