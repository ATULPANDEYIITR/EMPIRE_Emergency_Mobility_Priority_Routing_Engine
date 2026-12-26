# Security policy

## Supported scope
Security reports are welcome for the current Python CLI, C++17 routing library, scenario parser, optional FastAPI web application, SQLite scenario store, Docker packaging, and GitHub Actions workflow.

## Reporting
Please use GitHub's private vulnerability reporting feature for this repository where available. Do not publish exploit details, credentials, personal information, or operational emergency-service data in a public issue.

## Web application

The optional browser application is a single-operator local service. It binds to loopback by default and Docker Compose publishes it only on `127.0.0.1`. Optional bearer-token protection, TrustedHost validation, browser security headers, no-store API responses, validation-before-write, and a non-root restricted Docker profile are documented in [docs/security.md](docs/security.md). The bearer token is a shared credential, not per-user authentication or RBAC. Do not expose the service remotely without TLS termination, network controls, and a security review.

## Data handling
The simulator reads local scenario files and does not transmit them to a remote service. Do not commit credentials, real patient details, personal data, emergency call records, precise sensitive locations, or non-public operational road data. Keep secrets in the deployment environment, not in source control or `.env.example`.

## Response expectations
Reports should include the affected version or commit, reproduction steps using synthetic data, and the expected versus observed behavior. Do not include a real incident dataset in a report.
