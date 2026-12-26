# Deployment

## Supported deployment profile

EMPIRE provides two local execution modes:

- The original CLI Docker image (`Dockerfile`) for offline batch routing.
- The optional web application image (`Dockerfile.web`) for browser-based scenario management and route planning.

The web container runs as UID/GID 10001, stores its SQLite database in `/data`, and exposes port 8000 inside the container. Docker Compose publishes it only on host loopback.

## Start the browser application

```bash
cp .env.example .env
# Edit .env. For remote exposure, set a strong EMPIRE_API_TOKEN.
docker compose up --build -d
docker compose ps
docker compose logs -f empire
```

Open http://127.0.0.1:8000. The API reference is at http://127.0.0.1:8000/api/docs.

The Compose service uses a persistent named volume called `empire-data`. Stopping or recreating the container does not delete the volume.

## Local Python deployment

```bash
python -m pip install -e ".[app]"
empire-web --host 127.0.0.1 --port 8000
```

The default database path is `./data/empire.sqlite3`. Set `EMPIRE_DB_PATH` to choose another path.

## Configuration

| Variable | Default | Purpose |
|---|---|---|
| `EMPIRE_DB_PATH` | `./data/empire.sqlite3` | SQLite database path |
| `EMPIRE_API_TOKEN` | unset | Optional bearer-token protection; minimum 32 characters |
| `EMPIRE_ALLOWED_HOSTS` | `localhost,127.0.0.1` | Comma-separated accepted Host values |
| `EMPIRE_PORT` | `8000` | Host port in Docker Compose |

An empty token means scenario API endpoints are unauthenticated. This is intended only for a single trusted operator on loopback. Generate a secret with:

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Keep the value in a protected `.env` file or managed secret store. Never commit it.

## Operational checks

```bash
curl --fail http://127.0.0.1:8000/api/v1/healthz
curl --fail http://127.0.0.1:8000/api/v1/readyz
docker compose ps
```

Liveness reports that the process is running. Readiness verifies that the SQLite database can be queried.

## Backup and restore

Stop the app before a simple volume copy:

```bash
docker compose stop
docker compose cp empire:/data/empire.sqlite3 ./empire-backup.sqlite3
docker compose start
```

To restore, stop the service, replace the database file in the persistent volume with the backup, then start the service again. Protect backups and test restoration periodically. For zero-downtime backups use SQLite's online backup API rather than copying database files while the WAL may contain uncheckpointed records.

## Container security profile

The Compose service drops Linux capabilities, enables `no-new-privileges`, uses a read-only container root filesystem, mounts only `/data` as persistent writable storage, applies a process limit, and sets a 512 MiB memory limit. The health check calls the readiness endpoint.

## Remote deployment requirements

Do not publish the container directly to the public internet. For a controlled remote installation:
1. Place it behind a TLS-terminating reverse proxy.
2. Set a high-entropy API token and configure `EMPIRE_ALLOWED_HOSTS`.
3. Restrict ingress to approved operators and private networks.
4. Use managed secrets, monitoring, host-level logs, patching, and tested backups.
5. Complete security, privacy, legal, and emergency-agency reviews.

There is no deployment to a hosted provider, domain, or production emergency-service environment in this delivery. The web app is a self-hosted local management tool, not an operational dispatch system. See [application.md](application.md), [security.md](security.md), and [safety.md](safety.md).
