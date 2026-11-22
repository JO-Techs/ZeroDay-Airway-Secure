# API-Only Django Security Tests

For an API-only Django/DRF rewrite, use DRF `APIClient` with CSRF checks enabled for session-authenticated unsafe methods, SQLite for local iteration, and a required PostgreSQL CI lane.

## What Happened

Task t6 for ZeroDay-Airway-Secure defined a pre-implementation test strategy. The architecture exposes nine REST units and the user selected session + CSRF with SQLite locally and PostgreSQL in production. Docker was installed but its daemon was unavailable, so local test planning must not claim PostgreSQL validation.

## Takeaway

Keep browser testing out of an API-only target. Test middleware, permissions, persistence, uploads, state transitions, and error responses through the framework integration client; require a PostgreSQL lane before release and record the SQLite fidelity gap when that lane is unavailable.

## History

- 2026-11-22 (ZeroDay-Airway-Secure/t6): initial
