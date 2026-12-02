# ZeroDay Airways security controls

This document inventories security controls present in this repository, why they
matter, where they are implemented, and the risk categories they address. It is
an implementation map, not a penetration-test report, compliance certification,
or guarantee that the application is free of vulnerabilities.

The OWASP mappings below use the [OWASP Top 10:2025](https://owasp.org/Top10/2025/).
The CWE identifiers describe related weakness classes; they do not mean that
every instance of that weakness has been eliminated.

## CVE scope

No individual CVE numbers are claimed as fixed here. A CVE applies to a
particular vulnerable product and version, and whether it affects this
deployment depends on the exact dependency/image versions and runtime
configuration. The pinned versions in [`requirements.lock.txt`](../requirements.lock.txt)
make installs more reproducible; pinning does not prove that dependencies have
no known CVEs. Use a current software-composition/image scanner against the
lockfile and deployed image to produce a dated CVE report, then assess and
remediate each finding separately.

## Risk-category key

| Label | OWASP Top 10:2025 category |
|---|---|
| A01 | Broken Access Control |
| A02 | Security Misconfiguration |
| A03 | Software Supply Chain Failures |
| A04 | Cryptographic Failures |
| A05 | Injection |
| A06 | Insecure Design |
| A07 | Authentication Failures |
| A08 | Software or Data Integrity Failures |
| A09 | Security Logging and Alerting Failures |
| A10 | Mishandling of Exceptional Conditions |

Common CWE references used below include CWE-22 (path traversal), CWE-79
(cross-site scripting), CWE-89 (SQL injection), CWE-287 (improper
authentication), CWE-307 (excessive authentication attempts), CWE-352
(cross-site request forgery), CWE-362 (race condition), CWE-384 (session
fixation), CWE-434 (dangerous file upload), CWE-601 (open redirect), CWE-639
(authorization bypass through user-controlled key), and CWE-1021 (improper
restriction of rendered UI layers or frames).

## Implemented controls

### Identity, passwords, and sessions

| Control and implementation | Why it matters | Risk mapping |
|---|---|---|
| Passwords are checked against Django validators: minimum 12 characters, similarity to user attributes, common-password and numeric-only checks. Registration limits the value to 128 characters. | Reduces weak or easily guessed passwords and bounds input size. | A07; CWE-521 (weak password requirements), CWE-307 |
| Argon2 is the first configured password hasher. Django's PBKDF2 and bcrypt variants remain available for verifying/upgrading existing hashes. | Argon2 makes offline password cracking more expensive after a password database exposure. | A04, A07; CWE-916 (insufficient password hashing effort) |
| Usernames are format-bounded and unique case-insensitively; email is normalized to lowercase and unique. Duplicate registration errors do not reveal whether the username or email was already registered. | Avoids ambiguous account identities and reduces registration-based account enumeration. | A01, A07; CWE-20, CWE-200 |
| HTML and API login accept username or email and return a generic invalid-credentials message. Registration uses generic duplicate-account errors. Login rotates the Django session through Django's `login()` flow. | Generic errors reduce account enumeration; session rotation mitigates session fixation. | A07; CWE-287, CWE-384 |
| Login and registration have both API scoped throttles and HTML form throttles. Limits are listed in [Rate limiting](#rate-limiting). | Slows password guessing, credential stuffing, and account creation abuse. | A06, A07; CWE-307, CWE-400 |
| A profile stores an HMAC-SHA256 digest of the latest session key, not the raw key. On an authenticated request, [`SingleActiveSessionMiddleware`](../core/middleware.py) compares the presented session to that digest and logs out stale sessions. Login/logout signals set and clear the digest. | Limits an account to its latest login and avoids persisting a reusable raw session identifier in the profile. A stale browser/device is rejected the next time it makes a request. | A07; CWE-384 |
| Session lifetime is 30 minutes, with expiry refreshed on requests. Production session cookies are `Secure`, `HttpOnly`, `SameSite=Lax`, named with the `__Host-` prefix, use `Path=/`, and have no `Domain`. | Restricts cookie exposure to HTTPS, reduces script access and cross-site sending, and limits cookie scope/inactivity duration. | A02, A04, A07; CWE-614, CWE-1004, CWE-1275 |
| The CSRF cookie is `HttpOnly`, `SameSite=Lax`, and secure in production. The API provides a CSRF bootstrap endpoint; unsafe requests use Django CSRF middleware and DRF session authentication. Login/register API views are explicitly CSRF-protected; HTML logout is POST-only. | Stops another site from silently issuing state-changing requests with a user's session cookie. | A01, A07; CWE-352 |
| Login redirects validate `next` against the current host with Django's allowed-host check. Logout is a POST action. | Prevents untrusted redirect destinations and state changes through a cross-site GET request. | A01; CWE-601, CWE-352 |
| The login password field is masked by default. Its eye button toggles visibility locally and updates its accessible label/pressed state. | Improves usability without sending the password anywhere other than the normal login form. When shown, it can be seen by someone looking at the screen. | Security-adjacent usability feature; not an authentication control. |

Relevant files: [settings.py](../config/settings.py),
[forms.py](../accounts/forms.py), [serializers.py](../accounts/serializers.py),
[views.py](../accounts/views.py), [api_views.py](../accounts/api_views.py),
[signals.py](../accounts/signals.py), [security_tokens.py](../accounts/security_tokens.py),
[middleware.py](../core/middleware.py), and
[password-toggle.js](../static/js/password-toggle.js).

### Authorization and object ownership

| Control and implementation | Why it matters | Risk mapping |
|---|---|---|
| DRF defaults to session authentication and `IsAuthenticated`; public flight reads, CSRF bootstrap, health, and login/registration explicitly opt into anonymous access. | Makes authentication the default instead of relying on each new endpoint author to remember it. | A01, A07; CWE-306, CWE-287 |
| Booking list, detail, cancellation, and boarding-pass views filter by `request.user`. Avatar downloads are private and require the authenticated user to match the requested owner. Profile APIs operate only on the current user's profile. | Prevents IDOR/BOLA attacks where a user changes an object identifier to access another account's data. | A01; CWE-639 |
| User, flight, booking, review, and audit primary identifiers use UUIDs. UUIDs make casual enumeration harder but are not treated as authorization. | Adds defense in depth against simple sequential-ID guessing; ownership checks remain the actual access control. | A01; CWE-639 |
| Request serializers reject undeclared fields. Booking output fields are read-only; ownership, status, fare, and booking code are assigned or calculated by the server. | Prevents mass assignment and clients attempting to set protected model attributes. | A01, A06; CWE-915 (improperly controlled modification of dynamically-determined object attributes) |
| The admin site uses `django-otp`; staff must have a confirmed TOTP device to access the OTP admin. The API staff dashboard requires authenticated, staff, OTP-verified users. Provision, confirm, and reset commands are provided. | Adds a second factor to privileged control-plane access. | A01, A07; CWE-287 |
| `AdminIPAllowlistMiddleware` protects `/admin/`, `/django-admin/`, and `/api/admin/` when an allowlist is configured. Production settings require an explicit allowlist and check the direct peer IP. | Restricts administrative routes to trusted operator networks in addition to authentication/MFA. | A01, A02; CWE-284 |
| The Django admin path is `/django-admin/`; this is not treated as a secret or a substitute for access controls. User/profile/avatar admin operations are read-only or restricted; bulk admin actions are disabled. Flight and booking mutations record audit events. | Reduces accidental or broad privileged changes and makes admin access harder to misuse. Path relocation alone is not protection. | A01, A09 |

Relevant files: [settings.py](../config/settings.py),
[urls.py](../config/urls.py), [permissions.py](../core/permissions.py),
[middleware.py](../core/middleware.py), [otp_admin.py](../config/otp_admin.py),
[accounts/admin.py](../accounts/admin.py), [bookings/admin.py](../bookings/admin.py),
[flights/admin.py](../flights/admin.py), and
[MFA management commands](../accounts/management/commands).

### Booking integrity, concurrency, and checkout

| Control and implementation | Why it matters | Risk mapping |
|---|---|---|
| Booking creation runs transactionally, locks the target flight row with `select_for_update()`, and conditionally decrements seats only when enough remain. Cancellation locks the booking and conditionally changes only a confirmed booking before restoring seats. | Prevents concurrent requests from overselling the last seats or restoring seats multiple times. | A06, A08; CWE-362 |
| The database enforces nonnegative flight prices and booking totals, seats not exceeding capacity, arrival after departure, unique flight/departure pairs, and valid review ratings/uniqueness. | Keeps important invariants true even if a request-level check is bypassed or code changes. | A06, A08; CWE-20, CWE-682 (incorrect calculation) |
| Price is computed from the stored flight fare multiplied by the number of passengers. Clients cannot submit a price or discount. Passenger count is 1–6; names are trimmed, length-bounded, and reject control characters. Past flights and unavailable inventory are rejected. | Prevents price tampering and bounds malformed or abusive booking data. | A01, A05, A06; CWE-20 |
| Booking creation requires a UUID `Idempotency-Key`. The owner/key pair is unique; the server stores an HMAC request fingerprint. Identical retries return the original booking; reusing the key for a different request returns HTTP 409. | Prevents network retries from creating duplicate bookings or consuming inventory more than once. | A06, A08; CWE-362 |
| Checkout requires a client-generated UUID token. The backend stores only a keyed digest in the profile, grants one active token per account, expires it after 15 minutes, allows renewal of that same token, rejects a competing active token with HTTP 409, and consumes the token with booking creation. | Makes server-side checkout ownership authoritative and reduces replay/cross-tab collisions. | A01, A06, A08; CWE-639, CWE-362 |
| The flight page stores its token in per-tab `sessionStorage`, coordinates tabs with `BroadcastChannel`, and locks the form after 15 minutes idle or prolonged hidden-tab inactivity. It renews while active and disables submission if checkout could not be secured. The server token remains authoritative. | Prevents accidental collisions in the UI and provides a usability warning; client-side checks alone are not a security boundary. | A06; CWE-841 (improper enforcement of behavioral workflow) |
| Booking creation and checkout claims have dedicated throttles. Booking codes use Python's cryptographically secure `secrets` module. | Limits inventory hoarding attempts and reduces booking-code predictability. | A06, A07; CWE-400, CWE-330 |
| HTML booking and cancellation actions are POST-only and use Django CSRF protection. API mutations use CSRF-protected session authentication. | Prevents cross-site booking/cancellation requests. | A01; CWE-352 |

Relevant files: [bookings/services.py](../bookings/services.py),
[bookings/models.py](../bookings/models.py),
[bookings/serializers.py](../bookings/serializers.py),
[bookings/api_views.py](../bookings/api_views.py),
[bookings/views.py](../bookings/views.py),
[checkout-guard.js](../static/js/checkout-guard.js), and
[settings.py](../config/settings.py).

### Input handling, injection, and output safety

| Control and implementation | Why it matters | Risk mapping |
|---|---|---|
| Custom DRF serializers reject unexpected request properties. Fields have explicit formats/length bounds; airport codes are three letters, dates are parsed, reviews are 1–1000 characters, and ratings are 1–5. | Reduces malformed input, mass assignment, and unexpected code paths. | A05, A06, A10; CWE-20, CWE-915 |
| Application data access uses Django ORM filters and parameterized model operations. The health check's only application cursor query is the constant `SELECT 1`; database trigger SQL is part of a migration. | Avoids constructing SQL from attacker-controlled input. | A05; CWE-89 |
| Django template autoescaping is used; user review text is rendered as text rather than marked safe. The default content policy restricts resources to the same origin. | Limits stored/reflected script execution and reduces the impact of an output-encoding mistake. | A05; CWE-79 |
| A safe DRF exception handler returns a generic internal-error message instead of exception details. Avatar storage failures are logged server-side and return a generic client response. | Avoids exposing stack traces, SQL details, or filesystem internals to clients. | A02, A10; CWE-209 |
| Flight search validates allowed airport/date fields and limits the server-rendered result set; API results are paginated. | Reduces injection surface and unbounded result generation. | A05, A06; CWE-20, CWE-400 |
| Boarding-pass passenger names have CR/LF characters replaced before generating plain text; the download has a server-generated name, attachment disposition, `nosniff`, and `no-store`. | Prevents line/control-character injection in the generated file and limits browser interpretation/caching. | A05, A02; CWE-116 |

Relevant files: [core/serializers.py](../core/serializers.py),
[flights/serializers.py](../flights/serializers.py),
[bookings/serializers.py](../bookings/serializers.py),
[core/api.py](../core/api.py), [bookings/api_views.py](../bookings/api_views.py),
[bookings/views.py](../bookings/views.py), and the templates under
[`templates/`](../templates/).

### Personal data and file uploads

| Control and implementation | Why it matters | Risk mapping |
|---|---|---|
| Profile phone numbers and passenger names use a Fernet-backed `EncryptedTextField`. Reads decrypt; database writes encrypt; plaintext in a field that is expected to be encrypted is treated as a configuration/data error. Search/equality lookups are intentionally unsupported. | Reduces exposure of selected PII if database contents are read without the application encryption key. It is application-layer field encryption, not whole-database encryption. | A04; CWE-922 |
| Production requires a dedicated `PII_ENCRYPTION_KEY`; previous keys can be supplied for rotation. A `rotate_pii_encryption` command rewrites encrypted values with the active key. | Separates encryption from `SECRET_KEY` in production and enables controlled key rotation. Losing the key makes protected values unreadable. | A02, A04; CWE-321, CWE-798 |
| Avatar uploads are limited to 2 MiB and JPEG/PNG/WebP; the image decoder verifies actual format and dimensions (maximum 4096×4096). The stored filename is random, and the resolved path must remain directly inside the private avatar directory. | Mitigates oversized/decompression-bomb uploads, type spoofing, and path traversal. | A02, A06; CWE-22, CWE-434, CWE-400 |
| Avatar files live under `private_media`, are delivered through authenticated owner-scoped views, use a fixed response filename, `nosniff`, and `private, no-store`. Old files are deleted only after a successful database update. | Prevents public/static serving of private images and reduces exposure from guessed URLs or failed replacements. | A01, A02; CWE-639 |
| Phone and passenger-name data are not included in the audit event payload. Audit entries store actor/action/target metadata. | Avoids copying sensitive form values into the audit table. | A04, A09; CWE-532 |

Relevant files: [core/fields.py](../core/fields.py),
[accounts/models.py](../accounts/models.py),
[bookings/models.py](../bookings/models.py),
[accounts/services.py](../accounts/services.py),
[accounts/api_views.py](../accounts/api_views.py),
[accounts/views.py](../accounts/views.py), and
[PII rotation command](../accounts/management/commands/rotate_pii_encryption.py).

### HTTP, browser, and deployment hardening

| Control and implementation | Why it matters | Risk mapping |
|---|---|---|
| Production rejects missing/weak `DJANGO_SECRET_KEY`, `DEBUG=True`, wildcard/empty production hosts, missing admin allowlist, missing PII key, and non-PostgreSQL database URLs. Production PostgreSQL URLs must require TLS (`sslmode=require`, `verify-ca`, or `verify-full`). | Fails early on dangerous deployment configuration and protects application/database traffic in transit. | A02, A04; CWE-16, CWE-319 |
| Production enables HTTPS redirect by default, one-year HSTS with subdomains/preload, secure cookies, and proxy SSL recognition only when explicitly enabled. | Reduces HTTP downgrade and cookie interception risks. Proxy headers must only be trusted behind a proxy that overwrites client-supplied values. | A02, A04; CWE-319 |
| Global headers include `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, same-origin referrer policy, a restrictive Permissions Policy, and CSP (`default-src 'self'`, `form-action 'self'`, `frame-ancestors 'none'`, `base-uri 'self'`, `object-src 'none'`). API responses are `no-store`; other responses receive private caching. | Limits MIME sniffing, clickjacking, unnecessary browser capabilities, framing, and cross-origin resource execution. | A02, A05; CWE-1021, CWE-79 |
| Django's built-in OTP admin path has a narrowly scoped CSP exception for inline scripts/styles required by Django admin. | Preserves admin functionality while keeping the main application policy stricter. The exception increases the impact of an admin-page XSS and should not be broadened. | A02, A05; CWE-79 |
| Docker runs Gunicorn as non-root, keeps PostgreSQL on a private Compose network with no host-published database port, and binds the web port to loopback. WhiteNoise serves collected static assets; private uploads are mounted separately. | Reduces container privilege and accidental database/media exposure in the documented local setup. | A02, A03 |
| Compose is explicitly configured with `APP_ENV=development`, even though `DEBUG=False`; development cookie/HSTS/IP-allowlist behavior is therefore not equivalent to production. Production database caching uses `airways_shared_cache`; the deployment must create that cache table as described in the README. | Makes the environment boundary explicit: local Docker settings must not be mistaken for production hardening. | A02, A03 |

Relevant files: [settings.py](../config/settings.py),
[middleware.py](../core/middleware.py), [Dockerfile](../Dockerfile),
[compose.yaml](../compose.yaml), and [README.md](../README.md).

### Auditability and operational errors

| Control and implementation | Why it matters | Risk mapping |
|---|---|---|
| Audit events cover registration, login success/failure, logout, MFA provisioning/confirmation/reset, avatar replacement/download, booking creation/cancellation, boarding-pass download, staff dashboard access, and admin user/flight/booking changes. | Provides a database-backed record of selected security-relevant events and administrative actions. | A09 |
| Audit model `save`, `delete`, queryset `update`, `delete`, and `bulk_update` reject mutation. The admin makes events read-only. PostgreSQL installs a trigger rejecting direct `UPDATE`/`DELETE`; SQLite does not install that trigger. | Makes ordinary application/admin modification harder and adds database-level protection on PostgreSQL. It is not immutable against a database owner who can change schema/privileges or restore/replace the database. | A08, A09 |
| Unexpected DRF exceptions return a generic 500 body. Application logs use the console handler; no external alerting/SIEM or retention policy is configured by this repository. | Limits client-visible implementation details, while noting that alerting and centralized retention still require operations setup. | A09, A10 |

Relevant files: [audit.py](../core/audit.py),
[models.py](../core/models.py), [audit admin](../core/admin.py), and
[audit migration](../core/migrations/0002_alter_auditevent_actor.py).

## Rate limiting

Configured DRF rates in [settings.py](../config/settings.py):

| Scope | Limit |
|---|---:|
| Anonymous API requests | 120/hour |
| Authenticated API requests | 600/hour |
| Login | 5/minute |
| Registration | 3/hour |
| Booking creation | 10/hour |
| Checkout-session claim/renewal | 60/hour |

HTML form limits are separately enforced by [core/throttles.py](../core/throttles.py):
login is 5 attempts per minute per observed client IP, registration is 3 per
hour per observed client IP, and booking is 10 per hour per observed client IP.
Development uses process-local cache; production configures Django's shared
database cache. These are application-level controls, not a WAF, CAPTCHA,
distributed bot-detection system, or guarantee against a large distributed
attack. Correct proxy/client-IP configuration and production cache-table
provisioning are operational requirements.

## Not implemented or not established

These are intentional boundaries, not completed security controls:

- **Payments and PCI scope:** no payment gateway, card-data collection, payment
  state machine, signed webhook verification, event replay log, or refund
  workflow exists. Bookings are confirmed by the booking flow itself. Do not
  infer PCI compliance or payment-webhook protection.
- **Seat holds and virtual waiting room:** there is no seat-selection/cart or
  high-demand timed-release flow. The application reserves seats atomically
  during final booking; it does not create expiring Redis seat locks or queue
  tokens.
- **CAPTCHA/bot challenges:** no third-party challenge provider is configured.
  Throttles are present but do not distinguish humans from automation.
- **DevTools/timing checks:** no client timing token or minimum page-view delay
  is used; it would be bypassable and is not a robust anti-bot boundary.
- **MFA coverage:** TOTP protects staff/admin workflows; ordinary customer
  accounts do not have MFA in this implementation.
- **Account recovery and verification:** email ownership verification and
  password-reset flows are not implemented.
- **CVE/SCA status:** a lockfile is present, but this guide does not establish
  that dependencies or the container image are free of known CVEs. No CVE
  numbers should be inferred from OWASP mappings.
- **Data-at-rest scope:** Fernet encryption is applied to phone numbers and
  passenger names only. It does not encrypt all database fields, avatar files,
  backups, or logs. Configure storage/backup encryption and key custody at the
  infrastructure layer.
- **Audit monitoring:** audit records are not sent to an external immutable
  logging service, and automated alerting/retention controls are not configured.
- **Production verification:** the included Docker Compose file runs in
  development mode. Production HTTPS termination, proxy trust, IP ranges,
  PostgreSQL TLS, database/cache table provisioning, backup recovery, and
  monitoring must be verified in the target environment.

## Test evidence

Security coverage is primarily in
[test_auth_security.py](../tests/test_auth_security.py),
[test_bookings_security.py](../tests/test_bookings_security.py),
[test_catalog_files_admin.py](../tests/test_catalog_files_admin.py), and
[test_html_flows.py](../tests/test_html_flows.py). The previously recorded full
suite run passed 28 tests with two PostgreSQL-only tests skipped under SQLite.
The PostgreSQL audit-trigger and row-locking cases must be run against
PostgreSQL; the browser tab coordination has not been verified by an automated
real-browser test.

For production deployment steps and key/cache-table operations, see the
[README production guidance](../README.md#postgresql-for-production).
