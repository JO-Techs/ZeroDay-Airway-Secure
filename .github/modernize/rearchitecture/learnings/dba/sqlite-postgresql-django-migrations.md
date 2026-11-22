# SQLite PostgreSQL Django Migrations

Use portable Django ORM schema and constraints, with SQLite locally/tests and PostgreSQL in production.

## What Happened

For ZeroDay-Airway-Secure task t4, the rewrite started with source-grounded entities but no legacy database migration source. The DBA contract used Django custom User models, UUID domain IDs, explicit FKs/checks, private file metadata, and a dual-engine migration strategy.

## Takeaway

- Define a custom `AbstractUser` in the first migration; never add one after auth tables exist.
- Keep models portable; isolate PostgreSQL-specific SQL behind migration guards.
- Use additive-expand-backfill-contract migrations and call out irreversible data operations.
- Treat all ownership IDs and file names as server-owned invariants.

## History

- 2026-11-22 (ZeroDay-Airway-Secure/t4): initial portable Django SQLite/PostgreSQL migration guidance.
