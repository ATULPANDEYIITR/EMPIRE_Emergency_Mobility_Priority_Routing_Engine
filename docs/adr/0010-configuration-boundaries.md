# ADR 0010: Configuration boundaries

- Status: Accepted
- Date: 2026-12-26

## Context

The application has local SQLite, an optional bearer token, and an accepted-host list. Runtime values were read directly from environment variables inside the application factory. This keeps the deployment simple but spreads configuration policy across components and makes validation less discoverable.

## Decision

Introduce a typed settings boundary that parses environment values once, validates them before application startup, and exposes immutable configuration. Keep the routing core independent of web settings. The optional web layer may depend on settings; domain routing code may not.

## Consequences

Invalid ports, weak configured tokens, malformed allowed-host lists, and invalid database paths should fail at startup with actionable messages. Secrets must never be serialized into health responses, logs, scenario records, or support bundles. Configuration defaults remain loopback-first. Tests should build settings from explicit mappings rather than mutating process-wide environment state.

## Rejected alternatives

A large framework-based configuration dependency is not justified for this single-process local application. Environment access scattered throughout endpoint handlers makes deterministic tests and configuration review harder.
