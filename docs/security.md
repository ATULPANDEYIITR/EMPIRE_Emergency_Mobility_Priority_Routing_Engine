# Web application security

## Deployment boundary

The web application is designed for a single trusted operator on a local machine. Docker Compose publishes the service only on `127.0.0.1` by default. Do not change that binding or expose the service to a shared network without a security review.

## Implemented controls

- The container runs as an unprivileged UID/GID 10001.
- Compose drops Linux capabilities, enables `no-new-privileges`, uses a read-only root filesystem, mounts only the persistent data volume as writable, and limits memory and process count.
- FastAPI TrustedHost middleware permits localhost names by default and can be configured with `EMPIRE_ALLOWED_HOSTS`.
- An optional bearer token protects scenario list/read/write/delete and planning APIs. Configured tokens shorter than 32 characters are rejected.
- Token comparisons use constant-time `hmac.compare_digest`.
- Browser credentials are held in `sessionStorage` for the current browser session, not written to the scenario database.
- Security response headers include CSP, X-Content-Type-Options, X-Frame-Options, and Referrer-Policy.
- API responses use `Cache-Control: no-store`.
- The frontend renders server-supplied text using DOM text nodes, not HTML interpolation.
- Scenario payloads are validated by the existing domain validation before persistence.
- Scenario files and database contents are not uploaded to third-party services by the application.

## Token setup

Generate a high-entropy token locally:

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Place the value in a protected `.env` file as `EMPIRE_API_TOKEN`. Do not commit `.env`. The browser asks for the token when the API requires it.

The token is a single shared operator credential, not a user-account or role-based access-control system. Rotate it by changing the environment value and restarting the service.

## Remote access

For any remote deployment:
1. Keep the application behind a TLS-terminating reverse proxy.
2. Set a strong `EMPIRE_API_TOKEN` and configure the expected hostnames in `EMPIRE_ALLOWED_HOSTS`.
3. Restrict network access to named, authorized users or a trusted private network.
4. Use managed secret storage and rotate credentials.
5. Configure host-level monitoring, backups, patching, and incident response.
6. Review privacy and legal requirements for any real road or incident data.

The repository does not implement TLS, identity federation, per-user authorization, audit trails, rate limiting, or multi-tenant data isolation. Do not claim those controls are present.


## Request and storage limits

Scenario API write requests require a valid `Content-Length` header and are limited to 6 MiB. The routing-domain parser enforces its own node, road, request, and field validation limits. SQLite statements use bound parameters; database connections are closed at the end of each repository operation. Scenario records contain the submitted scenario JSON, so store only synthetic or otherwise approved data.

The service does not yet include per-user roles, rate limiting, audit-event retention, CSRF cookies, TLS termination, or multi-tenant isolation. The token is a shared bearer credential and must not be treated as enterprise identity management.


## Data at rest

SQLite data is stored on the operator-controlled host or Docker volume. On POSIX systems the application attempts to apply owner-only file permissions to the database file, while the Compose data volume is writable only by the unprivileged app user. This is not encryption. Use host- or volume-level encryption and restrict backup access wherever scenario data is sensitive.
