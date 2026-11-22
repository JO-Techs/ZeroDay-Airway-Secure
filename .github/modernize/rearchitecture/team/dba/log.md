# DBA Session Log

## [t4] Designed Django data model and migration strategy
- Data correctness: use Django custom user, UUID public IDs, normalized relational ownership, explicit constraints, and server-generated file/audit metadata.
- SQLite/PostgreSQL: keep portable ORM fields, foreign-key enforcement, separate production PostgreSQL settings, and migration validation on both engines.
- Migration guardrails: initial rewrite with no approved Mongo import; additive expansion/backfill/contract phases; explicit irreversible operations and owner/backfill assumptions.
- Learnings consumed: [architect/django-rest-rewrite-boundaries, teamlead/constitution-owner-boundaries]
