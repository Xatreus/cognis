# Operations and recovery

Use the [Windows quickstart](../README.md#try-it-on-windows) for the verified local path. The application remains version 0.5.0. Treat the following production and container procedures as verification steps before any shared use.

## Startup configuration

Start with the empty [environment example](../.env.example). The two modes are `demo` and `free_ai`. Both require `COGNIS_FREE_ONLY=true`. Keep development on 127.0.0.1. Set `COGNIS_ENV=production` explicitly for a managed deployment. Unknown environment names fail validation. Production requires a nonempty PostgreSQL URL or explicit persistent SQLite path, at least one exact HTTPS origin in `COGNIS_ALLOWED_ORIGINS` and a server-provisioned bearer key or JSON key-to-tenant mapping. Use independently generated keys of at least 32 printable non-space ASCII characters. Configuration errors should stop startup. Do not record secrets in shell history.

The single-key tenant defaults to `default`. Without any keys, development uses `local`. Pre-tenant rows belong to `legacy`. Keep these scopes distinct when upgrading. The browser keeps bearer state in memory until reload or replacement. The server does not issue session cookies or refresh tokens. Revoke or rotate keys at the server.

| Setting | Default and effect |
|---|---|
| `COGNIS_DATABASE_URL` / `COGNIS_DATABASE_PATH` | PostgreSQL URL takes precedence. SQLite uses `data/cognis.db` in the working directory by default. |
| `COGNIS_MAX_REQUEST_BYTES` | 65536 bytes per write request. JSON depth and container sizes are bounded separately. |
| `COGNIS_REQUESTS_PER_MINUTE` / `COGNIS_HTTP_CONCURRENCY` | 600 requests per peer per fixed minute, 32 concurrent admitted requests per process, including streams. Health probes and preflight have separate handling. |
| `COGNIS_JOB_WORKERS` / `COGNIS_TENANT_CONCURRENCY` | One scheduler thread by default and up to two simultaneous leases per tenant. Overall pending limit 256, per tenant 16. |
| `COGNIS_JOB_DEADLINE_SECONDS` | 60 seconds from first lease. The worker rechecks between trusted steps. |
| `COGNIS_RETENTION_DAYS` | 0 means manual deletion. Positive values permanently remove expired terminal assessments and saved reviews across tenants in batches of up to 100 of each at startup and periodically. Keep zero until the operator approves a retention policy. |
| `COGNIS_LOG_LEVEL` | INFO by default. Use WARNING, ERROR or CRITICAL to reduce structured application events. Disable proxy access logs containing query strings. |
| `COGNIS_ENABLED_PROVIDERS` | Empty by default. Independent eligibility and tenant approval are also mandatory. See [the matrix](evaluation_results.md#provider-compatibility). |

## Docker quickstart and verification

From the repository root with no deployment secrets or database overrides loaded, run the following in PowerShell.

```powershell
docker compose --profile api config --quiet
docker compose --profile api up -d --build --wait
docker compose port dashboard 8000
docker compose --profile api ps
Invoke-RestMethod http://127.0.0.1:8000/health/ready
docker compose --profile api exec -T cognis-api python -m app.releasegate --baseline baseline --target improved --require approval
```

Open the [dashboard](http://127.0.0.1:8000/dashboard) and run the [comparison walkthrough](recruiter-smoke-test.md). Restart with `docker compose --profile api restart cognis-api`. After readiness returns, verify the same assessment IDs, scores and downloads. Check that the process is non-root, the filesystem is read-only outside data and temporary storage and no Docker socket is mounted. Stop with `docker compose --profile api down`. Keep the named volume.

The raw API image defaults to production. Compose explicitly runs a loopback Demo on an internal network with a persistent SQLite volume. The [optional override](#postgresql-for-local-reports) connects the API to PostgreSQL. Starting the standalone postgres profile alone leaves the API backend unchanged. The worker protocol smoke command is in [CI](../.github/workflows/ci.yml). See the relay checks below.

On Docker Desktop the internal-only API was healthy but its port mapping returned `:0`. Start the full `api` profile. Expect `127.0.0.1:8000` from `docker compose port dashboard 8000`. Only the HAProxy relay joins the additional bridge with IP masquerading disabled. Its read-only [configuration](../haproxy.cfg) forwards TCP only to `cognis-api:8000` using Docker DNS. The API stays on the internal workspace without a default route. The relay needs no credentials, data volume or Docker socket. If readiness works inside the API but fails from Windows, check `docker compose logs --tail 20 dashboard` and confirm the configuration file is present.

## PostgreSQL for local reports

Use a recent Docker Compose v2 with inline config support. Back up existing data before upgrading. The override initializes a **fresh** PostgreSQL 16 volume. It leaves SQLite history in its existing volume and does not copy that history into PostgreSQL. The [PostgreSQL container](https://hub.docker.com/_/postgres) skips initialization scripts on an already initialized data directory. For that case use a reviewed existing role with migration rights and `COGNIS_DATABASE_URL` in the base Compose setup, or have the database owner provision the app role and schema first. Keep the volume intact.

From the checkout in PowerShell, enter two different strong passwords from a password manager. These are local database credentials. Demo still requires no inference key.

```powershell
$env:POSTGRES_PASSWORD = [System.Net.NetworkCredential]::new('', (Read-Host 'Database admin password' -AsSecureString)).Password
$env:COGNIS_DB_PASSWORD = [System.Net.NetworkCredential]::new('', (Read-Host 'Application database password' -AsSecureString)).Password
docker compose -f compose.yaml -f compose.postgres.yaml --profile api up -d --build --wait
Invoke-RestMethod http://127.0.0.1:8000/health/ready
```

The database is internal. The API receives only the application password via `PGPASSWORD`. The `cognis_app` role owns its schema for migrations and cannot create roles or databases. Administrators with access to Docker or the environment can inspect these secrets. Do not share expanded Compose configuration. Use the same two values in subsequent sessions. Changing an environment variable does not rotate a password in a populated database.

Open **Reports** and check for **Saved reviews · PostgreSQL**. Run a sandbox assessment and download its JSON. Import a sanitized recording and choose **Save counts to Reports**. Restart the database and compare the history and exported JSON after readiness recovers.

```powershell
docker compose -f compose.yaml -f compose.postgres.yaml --profile api restart postgres
```

To stop this setup while keeping its data, use `docker compose -f compose.yaml -f compose.postgres.yaml --profile api down`. Close the shell or clear the two password variables when finished. Running the base profile without a database URL returns to SQLite. Restore a matching backup before rolling back an application version.

## Upgrade, backup and restore

Stop writes and workers first. Keep an access-controlled copy of the prior build and configuration. Rehearse recovery on a separate isolated database. Backups and exported reports have separate retention schedules.

- **SQLite** Use SQLite's backup API on the configured file, including when WAL is enabled. For the default path run `python -c "import sqlite3; src=sqlite3.connect('file:data/cognis.db?mode=ro',uri=True); dst=sqlite3.connect('backup.sqlite'); src.backup(dst); print(dst.execute('PRAGMA integrity_check').fetchone()); dst.close(); src.close()"` from a protected working directory containing the database. Use a fresh backup filename and require an `ok` result. Restore to a separate path and point `COGNIS_DATABASE_PATH` at that copy with the PostgreSQL URL unset. Preserve the original.
- **PostgreSQL** With connection secrets supplied by the database administrator outside command history, use `pg_dump --format=custom --file=cognis.dump cognis`. Restore into a new, empty database with `pg_restore --exit-on-error --no-owner --dbname=cognis_restore cognis.dump`. Confirm schema ownership and permissions before changing the service URL.
- **Migration** Start the new build on the restored copy. Migrations 1–6 run transactionally. Verify readiness, the migration table, tenant counts, legacy history, an approved fixture, the comparison and report export. Restart once and repeat the checks. For rollback switch to the matching previous application and backup. Do not edit migration markers by hand.

## Troubleshooting

- A 401 requires the correct workspace bearer key in Settings. A 403 can indicate an unapproved origin. Check the public scheme, host and port.
- A 429 means the request or work limit was reached. Respect Retry-After where present and review pending work. A 503 can indicate a storage or worker outage. Check `/health/live`, `/health/ready` and authenticated `/health/components`. Inspect the request ID and job ID in application logs without attaching credentials.
- An unavailable score means insufficient or unverifiable evidence. Review the timeline and rerun the original plan. An export error preserves the assessment for retry.
- Unmeasured provider status is normal in Demo. Check the simulated telemetry tab when demonstrating fallback. No provider outage should block deterministic results.
