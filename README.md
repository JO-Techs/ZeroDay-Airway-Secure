# ZeroDay Airways — secure Django rewrite

A new server-rendered Django application with a same-origin Django REST Framework API. It preserves the airline booking experience—flight search/details/reviews, registration and login, profile and avatar management, bookings and cancellation, boarding-pass download, staff administration, an information page, and a health check—without importing the vulnerable source implementation.

For complete startup paths (Python/SQLite, host PostgreSQL, Docker Compose, and production-like staging checks), see [`setup.md`](setup.md).

The source repository `C:\Users\joelt\Development\ZeroDay-Airways` is a read-only behavior/UI reference. The target reuses the visual stylesheet and logo as static assets; it does not copy source application logic or enable URL-based avatar imports.

## Local development with SQLite

- Python 3.14 (Django 6.1.3 supports Python 3.14; dependency versions are pinned in `requirements.txt`).
- SQLite is the local default. Docker Compose below runs PostgreSQL locally.

PowerShell:

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.lock.txt
Copy-Item .env.example .env
```

Generate a fresh local key; paste the result into `.env` as `DJANGO_SECRET_KEY`:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Then initialize the database, add the synthetic flight catalog, and run:

```powershell
python manage.py migrate
python manage.py collectstatic --noinput
python manage.py seed_demo
python manage.py runserver
```

Open `http://127.0.0.1:8000/`. WhiteNoise serves the collected CSS and image assets even with `DJANGO_DEBUG=False`. After changing static assets, rerun `collectstatic`. New migrations encrypt existing profile phone numbers and passenger names. Local development derives a stable encryption key from `DJANGO_SECRET_KEY`; do not change that secret while retaining encrypted local data unless you configure its previous encryption key.

The `seed_demo` command adds 31 synthetic upcoming flights across international and domestic routes, with varied prices, aircraft, and seat availability. It adds missing departures without overwriting existing flight data; rerunning during the same week does not duplicate those rows. It does not create user accounts, passwords, reviews, or bookings. Register through the UI and create your own bookings/reviews. Create a staff account with `python manage.py createsuperuser`. The staff dashboard is `/admin/`; Django's staff-only control panel is `/django-admin/`. Health is available at `/api/health/`.

`.env` is ignored by git. Do not copy secrets from the source repository, check in actual credentials, or enable `DJANGO_DEBUG` in a deployed environment.

## Application features

| Page | URL | What you can do |
|---|---|---|
| Home | `/` | Browse featured upcoming flights and start a search |
| Search | `/search/` | Filter by 3-letter origin/destination codes and date |
| Flight details | `/flights/<flight-uuid>/` | Review schedule, price, seats and traveler reviews; book or post a review when signed in. Checkout is limited to one active tab/device per account |
| Register / log in / log out | `/accounts/register/`, `/accounts/login/`, POST `/accounts/logout/` | Create an account and manage your session |
| Profile | `/profile/` | Update your own profile and upload a private avatar |
| My bookings | `/bookings/` | View your own bookings |
| Booking detail | `/bookings/<booking-uuid>/` | View, cancel, or download a generated boarding pass for your booking |
| About | `/challenges/` | Read the informational page |
| Staff dashboard | `/admin/` | View operational counts; staff only |
| Django admin | `/django-admin/` | Manage permitted records; staff only |

The templates and DRF API use the same domain models and security rules. The site uses Django forms and session cookies; unsafe form submissions include CSRF tokens.

## Local Docker Compose (PostgreSQL)

Docker Desktop Compose runs the Django app and PostgreSQL on a private Compose network. The app is published only on `127.0.0.1:8000`; PostgreSQL has no host-published port. The database and private media use named volumes. This setup does not use or change a host PostgreSQL installation.

Create a separate Docker environment file so existing `.env` values remain untouched. Generate distinct random values and do not share or commit this file:

```powershell
if (Test-Path .env.docker) { throw ".env.docker already exists; preserve it and edit it deliberately." }
Copy-Item .env.example .env.docker
$djangoKey = (python -c "import secrets; print(secrets.token_urlsafe(48))").Trim()
$dbPassword = (python -c "import secrets; print(secrets.token_urlsafe(32))").Trim()
$lines = Get-Content .env.docker
$lines = $lines | ForEach-Object {
    if ($_ -like 'DJANGO_SECRET_KEY=*') { "DJANGO_SECRET_KEY=$djangoKey" }
    elseif ($_ -like 'POSTGRES_PASSWORD=*') { "POSTGRES_PASSWORD=$dbPassword" }
    else { $_ }
}
$lines | Set-Content -Encoding ascii .env.docker
Remove-Variable djangoKey, dbPassword
```

Validate and start the services:

```powershell
docker compose --env-file .env.docker config -q
docker compose --env-file .env.docker up --build -d
docker compose --env-file .env.docker exec web python manage.py seed_demo
Invoke-RestMethod http://127.0.0.1:8000/api/health/
```

The web container waits for PostgreSQL's health check, then runs migrations and collects static files before starting Gunicorn. WhiteNoise serves compressed, content-hashed static assets (including the CSS and logo) from `STATIC_ROOT`, so they work with `DEBUG=False` without exposing private uploads. After changing static assets or WhiteNoise configuration, rebuild the web image with `docker compose --env-file .env.docker up --build -d web`. Seed the catalog with `docker compose --env-file .env.docker exec web python manage.py seed_demo`; it adds up to 31 synthetic upcoming flights, does not overwrite existing records, and is safe to rerun during the same week. It does not create demo users/passwords. Create a staff user with `docker compose --env-file .env.docker exec web python manage.py createsuperuser`. In development, an empty admin allowlist is permitted; if you set one for Docker, use the actual trusted Docker bridge source network. Production requires an explicit allowlist. Confirm service state with `docker compose --env-file .env.docker ps`.

Use `docker compose --env-file .env.docker stop` to stop without removing containers, or `docker compose --env-file .env.docker down` to remove containers/network while retaining database and media volumes. Do not use `down --volumes` unless you intentionally want to permanently delete that Compose project's data. The local Compose command uses `APP_ENV=development` and keeps `DEBUG=False`; it is not a production deployment recipe. Production migrations should remain a deliberate deployment step with production TLS/database credentials and a separate migration role.

## REST endpoints

| Method and path | Access | Purpose |
|---|---|---|
| `GET /api/health/` | Public | Minimal database-backed readiness response |
| `GET /api/flights/` | Public | Bounded, paginated flight list; optional `origin`, `destination`, `date` filters |
| `GET /api/flights/{uuid}/` | Public | Flight details and plain-text reviews |
| `POST /api/flights/{uuid}/reviews/` | Session + CSRF | Create one bounded review per user/flight |
| `POST /api/checkout/session/` | Session + CSRF | Claim/renew a per-user checkout token; another active token receives HTTP 409 |
| `GET, POST /api/bookings/` | Session + CSRF for POST | Owner-only list and booking creation; POST requires UUID `Idempotency-Key` and `X-Checkout-Token` headers |
| `GET /api/bookings/{uuid}/` | Owner session | Booking detail |
| `POST /api/bookings/{uuid}/cancel/` | Owner session + CSRF | Atomic cancellation and seat restoration |
| `GET /api/boarding-pass/{uuid}/` | Owner session | Download a generated text boarding pass |
| `POST /api/auth/register/`, `POST /api/auth/login/` | Anonymous + CSRF | Registration and session login (throttled) |
| `POST /api/auth/logout/`, `GET /api/auth/me/` | Session; logout + CSRF | Session lifecycle |
| `GET, PATCH /api/profile/`, `POST /api/avatar/` | Own session; writes + CSRF | Profile and avatar management |
| `GET /api/avatar/{user_uuid}/` | Own session | Private avatar delivery; other IDs are not disclosed |
| `GET /api/admin/dashboard/` | Staff session + verified TOTP | Audited operational counts |

For API clients, first GET `/api/auth/csrf/` or a rendered form, then send the returned CSRF token in `X-CSRFToken` and retain the same-origin session cookie. Before creating a booking, POST `{"checkout_token":"<client-generated UUID>"}` to `/api/checkout/session/`; send the accepted token as `X-Checkout-Token` together with a UUID `Idempotency-Key` on the booking POST. A checkout token expires after 15 minutes without renewal. SessionAuthentication and Django middleware enforce CSRF on unsafe requests; do not disable those checks.

## PostgreSQL database access

Connect to PostgreSQL without publishing its port:

```powershell
docker compose --env-file .env.docker exec db sh -c 'exec psql -U "$POSTGRES_USER" -d "$POSTGRES_DB"'
```

In `psql`, use `\dt` to list tables, `\d+ flights_flight` to inspect a table, and `\q` to exit. Example query:

```sql
SELECT flight_number, origin, destination, depart_time, price, seats_available, capacity
FROM flights_flight
ORDER BY depart_time;
```

The current seed data contains 31 scheduled departures for the current seed week, in addition to any prior or user-created rows. Use `/django-admin/` to view/manage records in a browser after creating a staff user. The Compose database has no host-published port; do not publish PostgreSQL on a public interface.

### PostgreSQL for production

Set `APP_ENV=production`, `DJANGO_SECRET_KEY` (at least 50 random characters), `DJANGO_ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`, `ADMIN_IP_ALLOWLIST`, a generated Fernet `PII_ENCRYPTION_KEY`, and a `DATABASE_URL` such as:

```text
postgresql://airways_app:URL_ENCODED_PASSWORD@db.example:5432/airways?sslmode=require
```

The database URL must use PostgreSQL and `sslmode=require`, `verify-ca`, or `verify-full`; production rejects SQLite and missing/weak secrets. Generate the encryption key with `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"` and store it in a secrets manager, separate from `DJANGO_SECRET_KEY`. Set the admin allowlist to trusted operator IPv4/IPv6 addresses or CIDR networks (comma-separated); access is checked against the direct peer IP, not forwarded headers. When behind a reverse proxy, enforce the operator source-range allowlist at the proxy/ingress; do not treat an allowlisted proxy IP as the end-user's IP. Back up the database before applying migrations and make the encryption key available to the migration process. Run `python manage.py migrate`, `python manage.py createcachetable`, and `python manage.py collectstatic --noinput` using the migration/deployment role before starting app workers. Use a least-privilege application role and a separate migration role. Configure a trusted HTTPS reverse proxy; set `TRUST_PROXY_SSL_HEADER=True` only if that proxy strips incoming forwarded headers and overwrites the trusted protocol header. `DJANGO_SSL_REDIRECT` defaults to enabled in production. Session/CSRF cookies use `__Host-` names with Secure, HttpOnly, Path=/, no Domain, and SameSite=Lax in production; HSTS is enabled.

To rotate the PII encryption key, configure the new value as `PII_ENCRYPTION_KEY` and the old value(s) in comma-separated `PII_ENCRYPTION_PREVIOUS_KEYS`, deploy consistently to all workers, and run `python manage.py rotate_pii_encryption`. Verify success and make a fresh backup before removing old keys.

The `Dockerfile` builds a non-root Gunicorn image. WhiteNoise serves only collected static files; user uploads remain in private storage and must never be mounted to a public static/media server. Supply production environment settings at runtime and mount durable private storage for `private_media`. TLS termination and the external PostgreSQL service are deployment responsibilities. The local Compose file is for development only.

## Security and operations notes

For a control-by-control inventory, OWASP/CWE risk mapping, implementation paths, and security limitations, see [`docs/SECURITY_CONTROLS.md`](docs/SECURITY_CONTROLS.md).

- Anonymous API access is limited to flight reads, registration/login, CSRF token bootstrap, and health. All other API access defaults to session authentication.
- Authenticated resources are selected by `request.user`; booking detail, cancellation, avatar, and pass lookups are owner-scoped. Administrative routes require both staff status and the configured network allowlist.
- A new login becomes the account's only active session. Requests from an older browser/device are logged out and its server-side session is flushed. Sessions expire after 30 minutes of inactivity and refresh their expiry on requests.
- The flight booking page keeps a per-tab checkout token in `sessionStorage`, coordinates same-browser tabs with `BroadcastChannel`, warns/locks after 15 minutes idle, and asks the backend to claim/renew the token. The backend token is authoritative and also blocks checkouts from another browser/device. The browser lock is an accidental-collision safeguard, not a defense against a user who controls their browser.
- Booking creation is transactionally idempotent per owner and key: repeating a key with identical flight/passengers returns the original booking without consuming seats; using it for a different request returns HTTP 409. Seat inventory is row-locked and also decremented with a conditional database update. Prices are calculated from the stored flight fare and passenger count.
- Passwords use Django's configured Argon2-first password hashers and password validators. Login/registration use bounded throttles, and booking creation has a separate authenticated limit. The production cache is database-backed and shared through PostgreSQL.
- Django admin requires a confirmed TOTP device for staff login. From a trusted operator environment, run `python manage.py provision_staff_mfa <username>`, scan its one-time URI, then confirm enrollment with `python manage.py confirm_staff_mfa <username> <6-digit-code>`. The provisioning command prints the secret-bearing URI to its terminal; do not store it in logs or tickets. For a lost authenticator, run `python manage.py reset_staff_mfa <username>`, then re-provision and confirm; reset and enrollment actions are audited.
- Phone numbers and passenger names are encrypted at the application layer with Fernet before database storage. Equality/search lookups on these fields are intentionally unsupported. Back up the encryption key separately from the database; losing it makes the protected values unreadable.
- Search uses allowlisted airport-code/date fields and ORM filters. Reviews are bounded text, serialized as data, and autoescaped in HTML.
- Avatar uploads are capped at 2 MiB, decoded/verified as JPEG, PNG, or WebP, dimension-bounded, stored privately under random names, and only served to their owner. The old file is retained when validation or storage fails.
- Boarding passes contain booking data only after owner-scoped lookup; the client cannot select a path or filename. Downloads are attachment responses with `nosniff` and `no-store`.
- No arbitrary URL import/fetch feature is implemented. No CORS middleware or cross-origin credential policy is enabled.
- The default Content Security Policy is same-origin and disallows inline code; only Django's staff-only admin path allows inline initialization scripts/styles required by its built-in UI.
- Django's clickjacking middleware is enabled with `X-Frame-Options: DENY`; the CSP also sets `frame-ancestors 'none'`.
- This app has no seat-selection/cart/checkout hold step, so it does not reserve temporary inventory in Redis; final reservations remain atomic database transactions. A virtual queue is not enabled because there is no timed/high-demand release flow. CAPTCHA providers require external site/secret keys and are not integrated; booking and checkout endpoints instead have server-side throttles. A signed minimum page-view delay is not treated as an anti-bot security control because clients can bypass it.
- Audit events record account/session activity, avatar and boarding-pass access, booking transitions, staff dashboard access, and Django-admin changes without recording passwords, cookies, or submitted payloads. Application model/queryset operations reject updates/deletes; PostgreSQL additionally enforces an update/delete trigger. Audit rows cannot be deleted through admin.
- Payment processing and payment webhooks are not implemented. No card data is accepted or stored; payment-gateway signature verification and webhook replay protection must be added together with a selected provider's documented contract.
- Password hashing and application mitigations address vulnerability classes, not specific CVE identifiers. Evaluate installed dependency versions separately with a vulnerability scanner.

## Checks and tests

```powershell
python manage.py test
python manage.py makemigrations --check --dry-run
python manage.py check
```

Run the integration suite against the running Compose PostgreSQL database with:

```powershell
docker compose --env-file .env.docker exec web python manage.py test
```

For deployment checks, use production-equivalent environment settings and run `python manage.py check --deploy`. A production deployment, external TLS proxy, and managed PostgreSQL service still require verification in their deployment environment.

## Workstream ownership

See [`docs/IMPLEMENTATION_OWNERSHIP.md`](docs/IMPLEMENTATION_OWNERSHIP.md) for the preserved Joel / Alna / Abin assignments, shared model/API boundaries, and source read-only rule.