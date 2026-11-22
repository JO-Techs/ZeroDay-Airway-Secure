# Implementation ownership and shared boundaries

This secure rewrite preserves the ownership split in the read-only reference's `docs/TASK_SPLIT.md`. The names below denote project workstreams only; they are not instructions to contact people. The source repository remains untouched.

| Workstream owner | Assigned security areas | Target implementation boundary |
|---|---|---|
| Joel | Scaffold, infrastructure, docs, VULN-09/10 equivalents | Django project/settings, environment and database selection, deployment files, admin/audit integration, health/status behavior, and no arbitrary URL import/fetch feature |
| Alna | VULN-01/04/05/08 equivalents | `accounts` authentication/password/session flows and throttling; booking creation, owner scoping, cancellation, profile authorization, and session/CSRF tests |
| Abin | VULN-02/03/06/07 equivalents | `flights` search/review serialization and validation; `accounts.services` avatar validation/private delivery; booking-pass download safety and tests |

## Shared contracts

- Django templates and the same-origin JSON DRF API share the `accounts`, `flights`, and `bookings` models; neither interface may bypass domain validation or ownership checks.
- Sessions are authenticated with Django session cookies. All unsafe form/API requests require CSRF; no token or bearer-auth substitute is configured.
- Local development uses SQLite. Production startup requires PostgreSQL plus TLS-enabled `DATABASE_URL`, a strong environment-provided secret, explicit hosts, and secure cookies/transport settings.
- Public flight reads and `/api/health/` are the only anonymous reads. Bookings, profile, uploads/downloads, and admin summaries require the owning user or staff permission.
- Avatar files are private, MIME-verified image bytes with generated storage names. Boarding passes are generated for the authorized booking and do not resolve a caller-provided filename or path.
- No avatar URL import or arbitrary outbound-fetch endpoint exists.

## Code and evidence map

- Joel/platform: `config/settings.py`, `core/`, `Dockerfile`, `.env.example`, `README.md`.
- Alna/auth/bookings: `accounts/api_views.py`, `accounts/views.py`, `accounts/services.py`, `bookings/`.
- Abin/reviews/search/uploads/downloads: `flights/`, avatar validation in `accounts/services.py`, pass delivery in `bookings/`.
- Security guarantees are evidenced by the Django integration suite under `tests/`; the implementation report records the commands and gaps.
