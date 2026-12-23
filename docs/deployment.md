# Deployment

## Current delivery model

The repository provides a local Python CLI and a Docker image for repeatable execution. No hosted service, production account, infrastructure definition, or deployment credential was present in the starter repository. No external deployment has been performed.

## Docker

```bash
docker build -t empire-routing:local .
docker run --rm empire-routing:local --scenario examples/lucknow_demo.json
```

For a custom scenario, mount a read-only directory and point the CLI at the mounted file:

```bash
docker run --rm \\
  --mount type=bind,src="$(pwd)/scenarios",dst=/scenarios,readonly \\
  empire-routing:local --scenario /scenarios/operations.json
```

The container runs as an unprivileged user and does not expose a network service. Keep scenario files read-only in deployment environments and apply the host's normal image scanning and patching controls.

## Before operational integration

Treat this image as a route-planning component only. Any connection to dispatch, geographic data, telemetry, or emergency-service systems requires an independently reviewed adapter, authentication and authorization, observability, data-freshness enforcement, fail-safe behavior, and formal approval from the responsible organization. Complete the checks in `safety.md` before field use.
