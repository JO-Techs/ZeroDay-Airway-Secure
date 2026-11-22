# t10 — Secure Django application implementation

## Summary

Implemented a new server-rendered Django + Django REST Framework airline booking application in the secure target repository. The frontend and JSON API share Django domain services and data ownership rules. The read-only reference repository was not modified.

## Upstream Artifacts Consumed

- `.github/modernize/rearchitecture/artifacts/architecture_index.md` — unit and endpoint navigation.
- `.github/modernize/rearchitecture/artifacts/wire_contracts.yaml` — target REST paths, request fields, authentication, and ownership expectations.
- `.github/modernize/rearchitecture/artifacts/data-model.md` and `t4-dba.md` — UUID entities, relational ownership, SQLite/PostgreSQL portability, and migration requirements.
- `.github/modernize/rearchitecture/artifacts/t5-security.md` — secure session/CSRF, authorization, input, upload, admin, configuration, and test criteria.
- `.github/modernize/rearchitecture/artifacts/t6-teamlead.md` — security and runtime test matrix; test-client coverage adapted for the requested rendered frontend.
- `.github/modernize/rearchitecture/artifacts/project-structure.md` and `tech-stack.md` — read-only behavior/UI context and target Django app structure.
- `C:\Users\joelt\Development\ZeroDay-Airways\docs\TASK_SPLIT.md` — owner split preserved in target documentation; source remained read-only.

## Evidence Mapping

- `wire_contracts.yaml#flight-list, flight-search, flight-detail` → `flights/api_views.py`, `flights/views.py`, `tests/test_catalog_files_admin.py`.
- `wire_contracts.yaml#register, login-session, logout` and `t5-security.md#Authentication and Session Boundary` → `accounts/api_views.py`, `accounts/views.py`, `tests/test_auth_security.py`, `tests/test_html_flows.py`.
- `wire_contracts.yaml#bookings` and `t4-dba.md#Booking` → owner-filtered booking APIs and shared atomic services in `bookings/`; `tests/test_bookings_security.py`.
- `wire_contracts.yaml#profile, avatar, boarding-pass` and `t5-security.md#Upload and Download Boundary` → private profile/avatar/pass routes and generated storage/download handling; `tests/test_catalog_files_admin.py`, `tests/test_bookings_security.py`.
- `wire_contracts.yaml#admin, health` and `t5-security.md#Platform and Configuration Boundary` → `core/`, `config/settings.py`, and `tests/test_catalog_files_admin.py`.
- `TASK_SPLIT.md#Ownership matrix` → `docs/IMPLEMENTATION_OWNERSHIP.md` maps Joel/Alna/Abin scopes to non-conflicting target boundaries.

## Deliverables

- Django project and initial migrations for custom UUID users, profiles, private avatar metadata, flights/reviews, bookings/passengers, and audit events.
- Same-origin DRF API plus server-rendered landing/search/detail, auth, profile, booking list/detail/cancel, avatar, boarding pass, staff dashboard, and information pages.
- Pinned dependency lock, environment example, fail-closed production settings, PostgreSQL TLS requirements, session/CSRF controls, secure cookies/headers, bounded input/throttling, staff-only admin, audit hooks, and non-root Gunicorn Dockerfile.
- Seed command adds synthetic flights only to an empty catalog. Frontend reuses only the reference stylesheet and logo as static assets.
- No arbitrary URL import/fetch endpoint exists. Avatar uploads are content-verified, size/dimension limited, privately stored with generated names, and owner-served; boarding passes resolve through an owner-scoped booking and are generated as text attachments.

## Test Results

- Command: `python manage.py test`
- Passed: 17
- Failed: 0
- Skipped: 0
- Failure details: none in the final suite.
- Command: `python manage.py migrate --noinput` — passed; SQLite migrations applied.
- Command: `python manage.py makemigrations --check --dry-run` — passed; no model changes pending.
- Command: `python manage.py check` — passed; no issues.
- Command: production-configured `python manage.py check --deploy` — passed; no deployment warnings.
- Command: `python manage.py collectstatic --noinput` — passed; 159 static files collected on initial run, unchanged on final run.
- Command: `python -m pip check` — passed; no broken requirements.
- Live HTTP probe: passed for health, flight list/detail/search, page rendering, registration/login/logout, profile read/update, review creation, booking create/list/detail/cancel, avatar upload/download, boarding-pass download, staff dashboard, and staff Django admin pages.
- Seed verification: second `python manage.py seed_demo` skipped because the catalog already contained demo flights.

## Validation Gaps

- Docker CLI is present, but `docker info` failed because the Docker Desktop Linux engine pipe was unavailable (`npipe:////./pipe/dockerDesktopLinuxEngine`). The image was not built, and a local PostgreSQL integration/migration run was not possible. The production PostgreSQL URL/TLS and cookie configuration was validated through settings checks and subprocess tests; SQLite is the only database actually migrated/tested here.
- Rendered pages and full HTML journeys were exercised with Django's CSRF-enforcing test client and live HTTP requests. A separate Chromium/Playwright visual run was not performed.
- Boarding pass download is a generated UTF-8 text ticket, not a PDF.

- Local Django integration/security + server-rendered journey tests: PASS (17/17).
- Configuration, migration consistency, dependency checks, and static collection: PASS.
- Live endpoint/page probes: PASS.
- PostgreSQL and container build: UNVERIFIED (Docker daemon unavailable).
- Browser visual testing: UNVERIFIED.
