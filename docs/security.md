# Web application security

## Deployment boundary

The browser application is a local-first, single-operator scenario manager and offline route-planning simulator. Docker Compose publishes the default service only on `127.0.0.1`. Do not expose it to a shared network or the public internet without a security review and an approved remote access architecture.

## Implemented controls

- The web image runs as an unprivileged UID/GID 10001.
- Compose drops Linux capabilities, enables `no-new-privileges`, uses a read-only root filesystem, mounts only the data volume as writable, and limits memory and process count.
- TrustedHost middleware validates accepted hostnames.
- Optional bearer-token protection covers scenario and audit APIs. Configured tokens must contain at least 32 characters and are compared with constant-time comparison.
- API error responses use a stable machine-readable code and request ID; unexpected internals are not exposed in the error envelope.
- Request IDs are bounded and sanitized before they are returned in response headers.
- Optional process-local sliding-window quotas protect scenario/audit endpoints when enabled. The default request limit is zero (disabled).
- API write requests require Content-Length and are capped at 6 MiB. Scenario and transfer parsers enforce their own 5 MiB input caps and domain bounds.
- Scenario creation supports a scoped idempotency key. The key is never returned or written to the audit log.
- Scenario updates support optimistic revisions to prevent silent lost updates.
- Security response headers include CSP, X-Content-Type-Options, X-Frame-Options, and Referrer-Policy.
- API responses use `Cache-Control: no-store`.
- The browser renders server-supplied text with DOM text nodes rather than HTML interpolation.
- Scenario data is validated before persistence. SQLite statements use bound parameters.
- Audit metadata uses an allow-list and does not include request bodies, scenario JSON, or credentials.

## Token setup

Generate a high-entropy token locally:

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Place it in a protected `.env` file as `EMPIRE_API_TOKEN`. Do not commit `.env`. The browser stores the entered token in `sessionStorage` for the current browser session.

The token is a single shared operator credential, not user accounts or role-based access control. Rotate it by changing the environment value and restarting the service.

## Optional API quotas

The following settings are disabled by default or use a conservative local window:

| Variable | Default | Purpose |
|---|---:|---|
| `EMPIRE_RATE_LIMIT_REQUESTS` | 0 | Maximum scenario/audit API requests per client per window; 0 disables |
| `EMPIRE_RATE_LIMIT_WINDOW_SECONDS` | 60 | Sliding-window size in seconds |

The limiter uses the socket peer address and does not trust arbitrary forwarding headers. It is process-local, resets on restart, and is not shared across worker processes. For remote or multi-worker deployment, enforce quotas at a trusted reverse proxy or gateway.

## Audit and data retention

Scenario mutations and route/report actions produce minimal audit events. Audit records are stored in the same SQLite database and are not tamper-evident. Retention is not automated. The cleanup command defaults to dry-run; deletion requires the explicit `--execute` flag. Define and approve audit-retention policy before storing real operational metadata.

## Remote access requirements

For a controlled remote installation:
1. Place the application behind a TLS-terminating reverse proxy.
2. Configure a high-entropy bearer token and accepted hostnames.
3. Restrict ingress to approved users and trusted networks.
4. Configure gateway-level rate limits, monitoring, log retention, backups, and restore tests.
5. Use managed secrets and host/volume encryption.
6. Complete privacy, legal, emergency-agency, and security reviews.

The application does not provide TLS termination, user identity federation, per-user authorization, multi-tenant isolation, at-rest encryption, or a tamper-evident audit service. These must not be implied by the local deployment profile.
