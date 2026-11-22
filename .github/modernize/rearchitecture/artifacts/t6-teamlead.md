# t6 — Targeted Security and Runtime Test Strategy

## Scope and Basis

The target is an API-only Django REST Framework rewrite; no rendered UI or frontend is in scope. This strategy validates the target API contract and security guarantees without reproducing vulnerable behavior or using exploit payloads. It follows the user's Django session + CSRF choice, SQLite-local/PostgreSQL-production decision, and Joel/Alna/Abin ownership split.

The source reference was inventoried read-only for test assets. No test files were found, and its `package.json` has no `test` script (only `start`, `dev`, and `seed`). The target currently has no Django scaffold or canonical test command, so no baseline suite can run yet. Once scaffolded, the canonical command is `python manage.py test`; every module test must be discoverable through it.

## Validation Stack

- **Unit:** Django `TestCase` tests for serializers, permissions, policy helpers, settings validation, and state-transition rules.
- **API integration (primary):** Django test runner with DRF `APIClient`, real middleware, session authentication, CSRF checks, ORM, and database transactions. Use `APIClient(enforce_csrf_checks=True)` for CSRF-sensitive tests.
- **Database lane (required for release):** Run the full canonical test suite against PostgreSQL in CI using a managed service or Docker-backed PostgreSQL. Run the same suite against SQLite for local development. PostgreSQL-specific migrations, constraints, and transactional/concurrency behavior must not be certified from SQLite alone.
- **Local fallback:** Docker CLI is present (`29.1.2`), but `docker info` failed with exit code 1: `failed to connect to the docker API at npipe:////./pipe/dockerDesktopLinuxEngine ... The system cannot find the file specified.` Use SQLite locally until a PostgreSQL service is available; record this as reduced database fidelity, not as PostgreSQL validation.
- **Browser tier:** Not applicable. This is an API-only application; Node.js is present (`v24.18.0`), but Playwright/browser E2E adds no rendered-UI coverage. Use framework-native API integration tests and a live health-endpoint startup check.
- **Current environment note:** Python `3.14.6` is available, but Django is not installed in the active interpreter. The target has no scaffold, so implementation/testing must first provision the project environment and dependencies.

### Fallback Matrix

| Capability | Primary | Fallback | Gap to report |
|---|---|---|---|
| Database infrastructure | PostgreSQL integration lane, preferably in CI with a managed service or Docker | SQLite local test DB | PostgreSQL migration, locking, constraint, and concurrency semantics are not validated locally |
| API request testing | Django/DRF `APIClient` exercising the complete middleware stack | None; do not replace with mocked view calls | If middleware is bypassed, auth/CSRF evidence is invalid |
| Browser | N/A for API-only | N/A | No browser/UI rendering claim |
| External services | No third-party service is in the contract; disable outbound network in tests | Deterministic local stubs only if a future contract adds an external service | A stub cannot prove external-service availability |

Any later fallback from the PostgreSQL lane must record the attempted setup command and exact failure, and must not be represented as PostgreSQL coverage.

## Critical Journeys and Acceptance Criteria

1. **Account lifecycle and session security (Alna).** Register a unique user, confirm the stored password is hashed and never returned, obtain a session, and log out. Verify valid login rotates the session; invalid credentials produce the same public error shape for unknown and incorrect credentials; configured login throttling eventually returns `429`; unsafe authenticated requests without a valid CSRF token are rejected and the same operation with a valid token succeeds. Logout is POST, invalidates the session, and is CSRF-protected.
2. **Flight browse/search/details and reviews (Abin).** Read the public list and a flight detail with associated reviews; search with valid bounded airport codes; submit malformed, overlong, or unsupported search fields and verify field-level `400` responses. Create a review and verify it persists on detail read-back with author and flight set from the authenticated request, not caller-supplied values. Invalid rating/text writes nothing.
3. **Booking ownership and state changes (Alna).** As an authenticated user, create a booking for an existing flight and verify read-back and owner assignment. Verify list results are owner-filtered; a second user cannot retrieve or cancel the booking (403 or nondisclosing 404); callers cannot set owner, price, or status; failed/unauthorized cancellation leaves state unchanged; a valid owner cancellation follows the allowed transition and is atomic. Verify a missing flight creates no booking.
4. **Profile and avatar lifecycle (Abin).** Read/update only the current user's profile; attempts to alter immutable identity/role fields do not change them. Upload an allowed small image, read it back only through the authorized route, and verify a server-generated storage name. Reject unsupported content, invalid image bytes, and files over the configured size limit; a rejected replacement retains the previous avatar. Other users cannot fetch the private avatar.
5. **Boarding-pass authorization (Alna/Joel boundary).** The owner can retrieve the pass associated with their booking; a different user cannot obtain it (403 or nondisclosing 404), and a nonexistent booking returns 404. The request accepts a booking identifier only; file selection is resolved server-side and never from a caller-provided path/name.
6. **Staff administration, platform configuration, and health (Joel).** Staff can access the admin summary and nonstaff cannot; admin operations create the configured audit evidence. No debug/configuration route is exposed and responses never contain secrets or environment values. The health endpoint returns only the documented secret-free status. Production settings fail closed for missing/weak required environment configuration and enable secure session/CSRF cookies and transport/header protections; development settings use SQLite without weakening production defaults.

## Targeted Security Test Matrix

| Area / owner | Test evidence required |
|---|---|
| Session auth, password handling, throttling — Alna | CSRF-checked API client; anonymous/invalid-auth rejection; login error non-enumeration; password hash and response redaction; session-key rotation and invalidation; deterministic test throttle configuration with a `429` assertion |
| Booking authorization and state — Alna | Two-user fixtures; server-derived owner and immutable financial/state fields; list/retrieve/cancel isolation; no state mutation on rejected requests; permitted transition and transaction/seat invariants |
| Search/reviews — Abin | Strict allowlisted fields and bounds; invalid input returns structured `400`; review author/flight are server-derived; invalid review is not persisted; search results are bounded and use validated values |
| Upload/download — Abin | Allowlisted image type plus byte validation and size cap; generated storage name; old file remains on rejected replacement; authenticated owner-only avatar/pass access; no user-controlled filesystem path |
| Production configuration/admin/outbound access — Joel | Fail-closed environment validation; `DEBUG` disabled in production; secure cookies, host/origin, HTTPS/header settings checked; staff-only admin and audit event assertions; secret-free output; no arbitrary URL-fetch/import API or accepted unapproved URL field; outbound HTTP transport is disabled/guarded and remains uncalled during API tests |
| Health and public flight reads — shared | Health status is minimal/secret-free; list/detail/search public access and 404/400 behavior match the target contract |

For URL-fetch/SSRF protection, the test should assert route/serializer absence or rejection and verify that no outbound transport is invoked. Do not send requests to internal or public network targets. Do not place exploit strings or payloads in fixtures.

## Test Infrastructure and Data Rules

- Use Django's built-in test runner and DRF `APIClient`; do not add a separate test framework unless it is wired into `python manage.py test`.
- Provide shared test helpers for user/flight/booking creation, CSRF-token acquisition, two-user session setup, and controlled rate-limit settings. Test users and booking identifiers must be unique per test.
- Use transaction rollback for DB isolation; explicitly clear the throttle cache where needed. Use a temporary private media directory with cleanup for avatar and boarding-pass tests.
- Use a real PostgreSQL database in the required CI integration lane and SQLite in the local lane. No manual seed data or pre-existing database rows may be assumed.
- No message broker, cache service, or third-party API is present in the contract. Use Django's local test cache for throttle behavior. Prevent external network access in tests; fail tests on unexpected outbound calls rather than contacting services.
- Use synthetic, non-sensitive fixtures. Never use real credentials, production data, or actual personal/passport information.

## Test Layout and Execution

Create module-level test suites discoverable by the single canonical command. Minimum suggested grouping:

1. `tests/test_auth_security.py` — registration/login/logout, CSRF, password storage, session rotation, and throttling.
2. `tests/test_booking_security.py` — ownership, booking persistence, cancellation/state transitions, and boarding-pass authorization.
3. `tests/test_flights_reviews.py` — public list/search/detail, query validation, review validation and persistence.
4. `tests/test_profiles_avatars.py` — profile self-access and avatar upload/download validation.
5. `tests/test_platform_admin_health.py` — production settings checks, staff/audit behavior, absent URL-fetch surface, no outbound calls, and health output.

Each suite should include startup/configuration coverage for its module and at least one multi-step flow with setup, authenticated or anonymous action, response assertions, persisted read-back where applicable, and cleanup. The implementation owner for each area must run the module tests during their task and report passed/failed/skipped counts; any failed test means that task is not complete.

Required commands after scaffold:

- Canonical suite: `python manage.py test`
- Django deployment checks: `python manage.py check --deploy` under production-like settings/environment.
- Runtime startup: start the API with the documented Django server command, wait for readiness, then make an HTTP request to `GET /api/health/` and confirm the documented status/body contains no secret material.
- PostgreSQL CI lane: run `python manage.py test` with the production database engine and CI-provided PostgreSQL connection configuration; record the exact service setup and test command.

The tester must capture command, exit code, passed/failed/skipped counts, database backend, and any per-capability fallback gap. Runtime API validation must probe the implemented endpoints; passing unit tests alone does not establish that the server starts or routes respond.

## Evidence and Conformance Review

The final reviewer confirms: all 9 architecture units have test coverage; each owner has task-level tests for their security boundary; all critical journeys above have runnable evidence; the canonical suite includes all tests; PostgreSQL evidence exists for release; CSRF tests use enforced checks; denied operations leave no state changes; production settings and sensitive-output checks are exercised; the no-outbound-network guarantee is verified; and any missing capability or fallback is recorded with its exact cause. No security property may be claimed from a test that bypasses the relevant middleware, permission, storage, or database layer.

## Upstream Artifacts Consumed

- `.github/modernize/rearchitecture/artifacts/architecture_index.md` — unit reading guide, endpoint scope, and per-unit completion evidence.
- `.github/modernize/rearchitecture/artifacts/unit_graph.yaml` — nine API units and their dependencies.
- `.github/modernize/rearchitecture/artifacts/wire_contracts.yaml` — endpoint paths, authentication expectations, success/error behavior, and target constraints.
- `.github/modernize/rearchitecture/artifacts/data-model.md` — user, flight, booking, review, passenger, and stored-file test fixtures.
- `.github/modernize/rearchitecture/artifacts/t5-security.md` — **not available at task time**; not consumed. Security checks above are based on the user's explicit requirements and the architecture contracts.

## Evidence Mapping

- `architecture_index.md#Unit` → six critical journeys, ownership coverage, and the nine-unit completeness expectation in this strategy.
- `unit_graph.yaml#units` → unit-level test suites and multi-user dependencies for authentication, bookings, profiles, reviews, avatars, boarding passes, admin, flights, and health.
- `wire_contracts.yaml#contracts` → concrete endpoint, auth, CSRF, status/error, input-validation, and file-access assertions in the matrix.
- `data-model.md#Key entities summary` → isolated relational fixtures and write/read-back checks for users, flights, bookings, reviews, and passengers.
- User requirements in `board.md#User Input` → Django session + CSRF, local SQLite / production PostgreSQL, secure cookie requirements, owner split, prohibited arbitrary URL fetch, and targeted security-test obligations.

## Findings and Open Dependencies

- **HIGH (strategy input gap):** the assigned `t5-security.md` dependency was absent. The security owner has been notified. Align any additional t5 controls with this strategy before implementation-plan approval; do not silently treat this strategy as evidence that t5 was reviewed.
- No test execution was performed: the target has no Django project or test command yet. The future canonical command and required runtime/database evidence are defined above.
