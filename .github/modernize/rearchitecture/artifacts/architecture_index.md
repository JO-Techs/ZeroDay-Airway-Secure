# Architecture Index

## Implementation Guide

**This index is not the full contract. Do not implement from this file alone; follow the artifact paths below.**

### Global artifacts
- `unit_graph.yaml`
  - use: unit boundaries, public signatures, source anchors, dependencies, shared refs
  - consume: find your assigned unit and follow only its source anchors and shared refs
- `migration_boundary.yaml`
  - use: implementation scope
  - consume: implement `must_rewrite` only; source anchors are evidence, never rewrite targets
- `wire_contracts.yaml`
  - use: external REST contracts and target JSON signatures
  - consume: filter by `unit == <unit_name>` or `unit == global`
- `shared_modules.yaml`
  - use: shared source modules and target migration strategy
  - consume: filter `used_by_units` and keep `used_fields` to the unit_graph whitelist
- `cross_unit_state.yaml`
  - use: implicit session, database, and file ownership flows
  - consume: filter `writer.unit` or `reader.unit == <unit_name>`
- `project-structure.md`, `tech-stack.md`, `data-model.md`
  - use: source-grounded global context
  - consume: only as reference evidence; target schema and ownership remain for downstream design/implementation

### Unit: flights
- external trigger: GET flight list/search/detail
- read: `units/flights/behavior.yaml`, `units/flights/bindings.yaml`, `units/flights/unit_decomposition.yaml`
- relevant rows: wire contracts unit=flights; shared module mongo-db used_by_units; no unresolved cross-unit state
- completion evidence: list/detail/search contracts; safe bounded search; no raw database pattern; relevant tests/build evidence

### Unit: authentication
- external trigger: register/login/logout
- read: `units/authentication/behavior.yaml`, `units/authentication/bindings.yaml`, `units/authentication/unit_decomposition.yaml`
- relevant rows: wire contracts unit=authentication; auth-middleware shared refs; session flow to bookings
- completion evidence: password hashing, uniform auth errors, throttling, CSRF enforcement, session rotation and logout tests

### Unit: bookings
- external trigger: create/list/retrieve/cancel booking
- read: `units/bookings/behavior.yaml`, `units/bookings/bindings.yaml`, `units/bookings/unit_decomposition.yaml`
- relevant rows: wire contracts unit=bookings; auth-middleware/mongo-db shared refs; session and booking-to-pass state flows
- completion evidence: owner filtering, cross-owner reject/not-disclose behavior, atomic cancel, CSRF tests

### Unit: profiles
- external trigger: own profile read/update
- read: `units/profiles/behavior.yaml`, `units/profiles/bindings.yaml`, `units/profiles/unit_decomposition.yaml`
- relevant rows: wire contracts unit=profiles; auth-middleware/mongo-db shared refs; profile-avatar state flow
- completion evidence: self-only access, strict serializer, immutable fields, CSRF tests

### Unit: reviews
- external trigger: create flight review
- read: `units/reviews/behavior.yaml`, `units/reviews/bindings.yaml`, `units/reviews/unit_decomposition.yaml`
- relevant rows: wire contracts unit=reviews; auth-middleware/mongo-db shared refs
- completion evidence: strict rating/text validation, server-set owner/flight, CSRF tests

### Unit: avatars
- external trigger: upload/retrieve avatar
- read: `units/avatars/behavior.yaml`, `units/avatars/bindings.yaml`, `units/avatars/unit_decomposition.yaml`
- relevant rows: wire contracts unit=avatars; auth-middleware/mongo-db shared refs; profile-avatar state flow
- completion evidence: size/type/byte validation, generated name, authorized private serving, no URL-import route, upload tests

### Unit: boarding-pass
- external trigger: retrieve pass for booking
- read: `units/boarding-pass/behavior.yaml`, `units/boarding-pass/bindings.yaml`, `units/boarding-pass/unit_decomposition.yaml`
- relevant rows: wire contracts unit=boarding-pass; booking-to-pass state flow
- completion evidence: owner/staff lookup, no file-name/path input, authorized download tests

### Unit: admin
- external trigger: staff dashboard/admin actions
- read: `units/admin/behavior.yaml`, `units/admin/bindings.yaml`, `units/admin/unit_decomposition.yaml`
- relevant rows: wire contracts unit=admin; auth-middleware/mongo-db shared refs
- completion evidence: staff-only permission, no debug route/secret exposure, audit-hook tests

### Unit: health
- external trigger: health endpoint
- read: `units/health/behavior.yaml`, `units/health/bindings.yaml`, `units/health/unit_decomposition.yaml`
- relevant rows: wire contracts unit=health
- completion evidence: secret-free 200/503 response and startup/test evidence
