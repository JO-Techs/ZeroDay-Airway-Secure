# ZeroDay Airways setup and operations

This guide covers local development, the supported database options, Docker
Compose, and production-like staging checks on Windows. Commands use
PowerShell unless noted otherwise.

> **Do not overwrite existing environment files.** This repository may already
> have `.env` and `.env.docker` files. They contain local configuration or
> secrets; preserve them, never paste their values into chat or tickets, and
> do not commit them. The steps below create an environment file only when it
> does not already exist. Never run tests or migrations against production
> data unless following an approved deployment procedure.

## What runs where

| Mode | Django app | Database | Intended use |
|---|---|---|---|
| Python + SQLite | Windows virtual environment, Django development server | Local `db.sqlite3` | Quick development and tests |
| Python + PostgreSQL | Windows virtual environment, Django development server | PostgreSQL on the host or a managed development instance | PostgreSQL-backed development |
| Docker Compose | Containerized Django/Gunicorn | PostgreSQL container on a private Compose network | Local integration/testing with PostgreSQL |
| Production-like staging | Gunicorn/container or deployment platform | Isolated PostgreSQL with TLS | Validate deployment configuration before production |
| Production | Deployment platform and trusted HTTPS ingress | Managed PostgreSQL with TLS | Real deployment; not provided by the local Compose profile |

The Compose file explicitly uses `APP_ENV=development`. It is not a production
deployment configuration. TLS termination, production secrets, network
boundaries, backups, monitoring, and an external production PostgreSQL service
must be supplied by the deployment environment.

## Prerequisites

- Windows 10/11 with PowerShell.
- Python 3.14 and the Python launcher (`py`), or an equivalent Python 3.14
  installation.
- Git, if cloning the repository.
- Docker Desktop with Docker Compose v2 for container-based setup.
- PostgreSQL 17 for host-PostgreSQL setup (optional).

From the repository root, confirm the expected files are present:

```powershell
Get-ChildItem manage.py, requirements.lock.txt, compose.yaml, Dockerfile
```

## Python environment

Create and activate a virtual environment, then install the pinned dependencies:

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.lock.txt
```

If PowerShell blocks activation, use the venv interpreter directly instead:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.lock.txt
.\.venv\Scripts\python.exe manage.py check
```

Do not install packages globally just to run this project. The lockfile pins the
application dependencies for reproducible installs.

## Configure environment variables safely

The application loads a root `.env` file when present. Environment variables
already set in the process take precedence over values loaded from that file.
At minimum, local settings need a strong `DJANGO_SECRET_KEY`; production also
requires explicit allowed hosts, PostgreSQL TLS, PII encryption key, and
administrative IP ranges.

If `.env` does not exist, create it from the example:

```powershell
if (Test-Path .env) {
    Write-Output ".env already exists; leaving it unchanged."
} else {
    Copy-Item .env.example .env
    Write-Output "Created .env from .env.example. Set a fresh DJANGO_SECRET_KEY before starting."
}
```

Generate a key locally and paste it into your private environment configuration
without sharing or committing it:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

The generated secret should be set as `DJANGO_SECRET_KEY`. Production checks
require at least 50 characters and at least 16 distinct characters. Never reuse
the secret from another application or environment.

To confirm only the presence of the key without printing its value:

```powershell
if ($env:DJANGO_SECRET_KEY) {
    Write-Output "DJANGO_SECRET_KEY is set in this PowerShell process."
} else {
    Write-Output "DJANGO_SECRET_KEY is not set in this process; check your private .env configuration."
}
```

The application itself validates its configuration on startup. If an existing
environment file is incomplete, edit it deliberately rather than replacing it.

## Option 1: Python development with SQLite

SQLite is the default when `DATABASE_URL` is empty. Set the environment to
development in `.env`; the example file already uses that mode. With the
virtual environment active:

```powershell
python manage.py check
python manage.py migrate
python manage.py collectstatic --noinput
python manage.py seed_demo
python manage.py runserver
```

Open [http://127.0.0.1:8000/](http://127.0.0.1:8000/). The development server
serves the application; WhiteNoise serves collected static assets. Rerun
`collectstatic` after static-file changes.

The SQLite database is `db.sqlite3` in the repository. It is suitable for local
development and quick tests, not concurrent production traffic. To inspect it,
use a SQLite GUI or Python tooling; PostgreSQL `psql` commands below do not apply
to SQLite.

`seed_demo` adds synthetic flights and does not create user accounts or
passwords. Register through the UI, or create a local staff account:

```powershell
python manage.py createsuperuser
```

The staff dashboard is `/admin/`; Django admin is `/django-admin/`. Django admin
requires a confirmed TOTP device for staff. See
[Staff MFA](#staff-mfa-for-admin-access).

## Option 2: Python development with host PostgreSQL

This mode runs Django in `.venv` and connects to a PostgreSQL service installed
on Windows or a separate development database. It does not use or modify the
Compose database.

### Start or check the Windows PostgreSQL service

List PostgreSQL services:

```powershell
Get-Service *postgres*
```

If the intended service is stopped, start that specific service from an
administrator PowerShell window using the exact service name shown above:

```powershell
Start-Service -Name 'postgresql-x64-17'
```

Use the name appropriate to your installed PostgreSQL version. Confirm it is
running:

```powershell
Get-Service *postgres* | Select-Object Name, Status
```

### Create a separate development role and database

Connect as a PostgreSQL administrator using the installed `psql` client:

```powershell
psql -h localhost -U postgres -d postgres
```

At the `psql` prompt, create a development-only login role and database. Set
the role password interactively using `\password`; do not put a real password
in a shell command or source file:

```sql
CREATE ROLE airways_dev LOGIN;
\password airways_dev
CREATE DATABASE airways_dev OWNER airways_dev;
\q
```

If the role/database already exist, do not recreate or overwrite them; inspect
their ownership and use an appropriately authorized development database.

Set `DATABASE_URL` in the local `.env` to the development database. URL-encode
reserved characters in the username/password. This is a local-development
connection, so it does not need `sslmode` if PostgreSQL is bound to loopback:

```text
DATABASE_URL=postgresql://airways_dev:<URL-ENCODED-PASSWORD>@127.0.0.1:5432/airways_dev
```

Keep the real URL private. If using a remote development database, require TLS
and use that provider's approved connection string.

Apply migrations and start the app:

```powershell
python manage.py check
python manage.py migrate
python manage.py collectstatic --noinput
python manage.py seed_demo
python manage.py runserver
```

Inspect the host database with:

```powershell
psql -h localhost -U airways_dev -d airways_dev
```

Inside `psql`, `\dt` lists tables, `\d+ flights_flight` describes the flights
table, and `\q` exits. Use the database name and role you configured.

## Option 3: Docker Compose with PostgreSQL

Docker Compose runs the Django/Gunicorn web service and PostgreSQL. PostgreSQL
has no host-published port; the app is bound to `127.0.0.1:8000`, and database
and media data use named Docker volumes. This setup is development mode, not
production.

Check Docker Desktop and Compose:

```powershell
docker version
docker compose version
```

Compose reads `.env.docker` for variable interpolation. If there is no such
file, copy the template and fill it with unique local values. The conditional
is deliberate: it does not overwrite an existing file.

```powershell
if (Test-Path .env.docker) {
    Write-Output ".env.docker already exists; leaving it unchanged."
} else {
    Copy-Item .env.example .env.docker
    Write-Output "Created .env.docker. Set fresh DJANGO_SECRET_KEY and POSTGRES_PASSWORD values before starting."
}
```

Set distinct fresh values for `DJANGO_SECRET_KEY` and `POSTGRES_PASSWORD` in
`.env.docker`; do not reuse production credentials. Leave `APP_ENV` as the
Compose-defined development mode. Then validate configuration without printing
resolved secret values and start services:

```powershell
docker compose --env-file .env.docker config -q
docker compose --env-file .env.docker up --build -d
docker compose --env-file .env.docker ps
```

The web container waits for PostgreSQL, runs migrations and `collectstatic`,
then starts Gunicorn. Check health and seed optional synthetic flights:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/health/
docker compose --env-file .env.docker exec web python manage.py seed_demo
```

Create a staff account when needed:

```powershell
docker compose --env-file .env.docker exec web python manage.py createsuperuser
```

Follow [Staff MFA](#staff-mfa-for-admin-access) to enable Django admin.

### Docker database, logs, restart, and stop

Connect to the Compose PostgreSQL service:

```powershell
docker compose --env-file .env.docker exec db sh -c 'exec psql -U "$POSTGRES_USER" -d "$POSTGRES_DB"'
```

Useful `psql` commands: `\dt` lists tables, `\d+ bookings_booking` describes
bookings, `\d+ flights_flight` describes flights, and `\q` exits. For example:

```sql
SELECT flight_number, origin, destination, depart_time, price, seats_available
FROM flights_flight
ORDER BY depart_time;
```

Follow logs or inspect service health:

```powershell
docker compose --env-file .env.docker logs -f web db
docker compose --env-file .env.docker ps
Invoke-RestMethod http://127.0.0.1:8000/api/health/
```

Rebuild after code or dependency changes:

```powershell
docker compose --env-file .env.docker up --build -d
```

Stop containers while preserving data, or remove containers/network while
retaining named volumes:

```powershell
docker compose --env-file .env.docker stop
docker compose --env-file .env.docker down
```

**Do not use `docker compose down --volumes` unless you intentionally want to
delete the Compose database and private-media volumes.** This permanently
removes persisted local data.

### Optional PostgreSQL host port for local tools

The default Compose configuration intentionally does not publish PostgreSQL.
Prefer using `docker compose exec db ...` as shown above. If you deliberately
need a desktop database client, add a temporary loopback-only port mapping to
your own Compose override file and ensure the port is bound only to
`127.0.0.1`; do not publish PostgreSQL to a LAN or public interface.

## Database management and backup

The application runs migrations automatically at Compose web startup in this
development setup. For native Python modes, apply them explicitly with
`python manage.py migrate`. Check migration drift with:

```powershell
python manage.py makemigrations --check --dry-run
```

Protect database backups as sensitive data. Database backups do not include
`private_media`, and a local copy is not a production-grade backup/restore
procedure. Production backups should be encrypted, access-controlled, retained,
and regularly restore-tested. Keep the PII encryption key separately protected;
without the correct key, encrypted phone numbers and passenger names cannot be
decrypted.

## Tests and checks

### Run tests with SQLite

Use an isolated in-memory test database; this avoids running the test suite
against the working `db.sqlite3`:

```powershell
$previousAppEnv = $env:APP_ENV
$previousDatabaseUrl = $env:DATABASE_URL
try {
    $env:APP_ENV = 'test'
    $env:DATABASE_URL = 'sqlite:///:memory:'
    python manage.py test
} finally {
    if ($null -eq $previousAppEnv) { Remove-Item Env:APP_ENV -ErrorAction SilentlyContinue }
    else { $env:APP_ENV = $previousAppEnv }
    if ($null -eq $previousDatabaseUrl) { Remove-Item Env:DATABASE_URL -ErrorAction SilentlyContinue }
    else { $env:DATABASE_URL = $previousDatabaseUrl }
}
```

This test database is temporary. Tests marked as PostgreSQL-only will be
skipped by SQLite.

### Run tests with PostgreSQL

Run the app tests against a dedicated development/test PostgreSQL database,
never a production database. The Django test runner creates a separate
`test_...` database and destroys it after the run; the database role needs
permission to create and drop that test database.

For Docker Compose:

```powershell
docker compose --env-file .env.docker exec web python manage.py test
```

For a host PostgreSQL setup, ensure `.env` points to a dedicated test database
and then run:

```powershell
python manage.py test
```

PostgreSQL-specific row-locking and audit-trigger checks need a PostgreSQL
backend. SQLite passing does not validate those database-specific behaviors.

### Standard checks

```powershell
python manage.py check
python manage.py makemigrations --check --dry-run
python -m pip check
git diff --check
```

For JavaScript syntax checks where Node.js is installed:

```powershell
node --check static\js\checkout-guard.js
node --check static\js\password-toggle.js
```

## Production-like staging and deployment checks

Use an **isolated staging environment**, staging-only secrets, staging
PostgreSQL, and a staging hostname. Do not point test commands at production.
The staging deployment must use `APP_ENV=production` to exercise the strict
production configuration checks; Compose is hard-coded to development mode and
must not be treated as production.

### Required staging configuration

Supply these settings through a secret manager or protected runtime
environment—not a committed file:

- `APP_ENV=production`
- `DJANGO_DEBUG=False`
- `DJANGO_SECRET_KEY`: fresh random secret, at least 50 characters and 16
  distinct characters
- `DJANGO_ALLOWED_HOSTS`: exact staging hostnames, no wildcard
- `CSRF_TRUSTED_ORIGINS`: exact HTTPS origins used by the browser
- `DATABASE_URL`: PostgreSQL URL using `sslmode=require`, `verify-ca`, or
  `verify-full`
- `PII_ENCRYPTION_KEY`: valid dedicated Fernet key; keep key material outside
  source control and separate from the Django secret
- `ADMIN_IP_ALLOWLIST`: trusted operator IPv4/IPv6 addresses or CIDR networks
- `DJANGO_SSL_REDIRECT=True` unless the trusted TLS ingress arrangement has
  been explicitly verified
- `TRUST_PROXY_SSL_HEADER=True` only behind a trusted proxy that strips
  incoming forwarded headers and overwrites the forwarded-protocol header

Production settings reject missing/weak secrets, wildcard allowed hosts,
missing admin IP allowlist, missing PII encryption key, non-PostgreSQL database
URLs, and PostgreSQL URLs without TLS mode. The production cache is database
backed, so provision its table before serving requests.

Generate a Fernet key in a secure environment if one is needed:

```powershell
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Place the generated value directly into your secret manager. Do not include
actual credentials in deployment logs, shell history, chat, or this guide.
URL-encode any reserved characters in PostgreSQL URL credentials.

### Validate staging settings and release

Run the following using the staging environment variables and a staging
database, before starting application workers:

```powershell
python manage.py check --deploy
python manage.py migrate --noinput
python manage.py createcachetable
python manage.py collectstatic --noinput
python manage.py test
```

The test command should normally use a separate staging test database, not the
staging application database. If the deployed image is the test environment,
run tests in CI or a separate test job instead of inside the serving container.
When using production-mode settings for validation, point `DATABASE_URL` to
the isolated staging/test PostgreSQL instance; the Django test runner will
create a separate test database from it. Never run this command against a
production database.
Use separate least-privilege migration and application database roles where
the deployment platform supports them.

Start the application with Gunicorn after those deployment steps:

```powershell
gunicorn config.wsgi:application --bind 0.0.0.0:8000 --workers 3 --access-logfile - --error-logfile -
```

The supplied [Dockerfile](Dockerfile) runs Gunicorn as non-root, collects
static files, and does **not** run migrations automatically. Apply migrations,
create the cache table, and collect static files as controlled release steps.
Mount durable private storage for `private_media`; never expose it through a
public static/media server.

### Staging smoke tests

From the staging network/host:

1. Request `https://<staging-host>/api/health/`; expect a minimal `{"ok": true}`
   response.
2. Verify HTTP requests redirect to HTTPS and inspect responses for HSTS,
   CSP, `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, and
   secure `__Host-` session/CSRF cookies.
3. Load static CSS/JavaScript and check that registration/login pages render.
4. Register a staging-only user, log in, and verify incorrect credentials
   return a generic message and repeated attempts are throttled.
5. From two separate browser sessions, verify the newer login invalidates the
   older session; verify profile, avatar, booking, and boarding-pass access is
   owner-scoped.
6. Exercise a booking and cancellation; verify server-computed totals, seat
   counts, identical idempotent retry behavior, changed-request conflict, and
   protection against two simultaneous bookings for the last seat.
7. Test admin only from an allowlisted operator network after enrolling and
   confirming staff TOTP. Verify a non-allowlisted source cannot access
   administrative routes.
8. Upload valid and invalid avatars; verify size/type/dimension checks and
   owner-only download behavior.
9. Verify PostgreSQL audit events cannot be updated/deleted through the
   application and that the PostgreSQL trigger rejects direct mutation using
   an appropriately authorized test account.
10. Review app, proxy, and database logs for startup errors and expected
    security events. Do not log passwords, session cookies, provisioning URIs,
    database URLs, or encryption keys.

These are operational smoke checks, not a penetration test or a substitute for
security review, dependency scanning, restore tests, and monitoring.

## Staff MFA for admin access

Create a staff account using a trusted operator environment:

```powershell
python manage.py createsuperuser
```

Provision its authenticator:

```powershell
python manage.py provision_staff_mfa <username>
```

The command prints a secret-bearing provisioning URI once. Scan it into an
authenticator app over a trusted channel; do not capture it in logs, tickets,
screen shares, or chat. Confirm using the current six-digit authenticator code:

```powershell
python manage.py confirm_staff_mfa <username> <6-digit-code>
```

If the authenticator is lost, an authorized operator can reset and re-enroll:

```powershell
python manage.py reset_staff_mfa <username>
python manage.py provision_staff_mfa <username>
python manage.py confirm_staff_mfa <username> <6-digit-code>
```

## Related documentation

- [Security controls and OWASP/CWE mapping](docs/SECURITY_CONTROLS.md)
- [Implementation ownership](docs/IMPLEMENTATION_OWNERSHIP.md)
- [Project README](README.md)
