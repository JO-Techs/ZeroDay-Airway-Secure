# t4 - Django Data Model and Migration Strategy

## Summary

The target uses a single PostgreSQL-compatible Django ORM schema. Local development and tests use SQLite; production uses PostgreSQL. The rewrite has no MongoDB migration source and must not copy legacy identifiers or embedded-document assumptions. Exposed object IDs should be UUIDs, ownership and integrity use foreign keys, and all mutations use Django transactions and database constraints.

## Upstream Artifacts Consumed
- `artifacts/architecture_index.md` - domain units and implementation boundaries
- `artifacts/data-model.md` - reference entities and relationships
- `artifacts/unit_graph.yaml` - unit dependencies and source anchors
- `artifacts/cross_unit_state.yaml` - session, profile/avatar, and booking/pass ownership flows
- `artifacts/wire_contracts.yaml` - API behavior and identifier conventions
- `constitution.md` - session/CSRF, SQLite/PostgreSQL, least-privilege, and audit requirements

## Evidence Mapping
- `cross_unit_state.yaml#authenticated-session` -> `User` + session-owned foreign keys and server-set `owner_id`
- `cross_unit_state.yaml#profile-avatar-link` -> `User 1:1 Profile`, `AvatarAsset 1:1 Profile`
- `cross_unit_state.yaml#booking-boarding-pass` -> `Booking.owner` and `BoardingPass.booking`
- `wire_contracts.yaml#bookings` -> `Booking`, `Passenger`, flight snapshot fields, atomic cancellation
- `wire_contracts.yaml#review-create` -> `Review` unique user/flight constraint and bounded fields
- `wire_contracts.yaml#avatar` and `wire_contracts.yaml#boarding-pass` -> private generated-name file metadata
- `constitution.md#owner-boundaries` -> application ownership and audit boundaries

## Database and Environment Strategy

| Environment | Database | Django configuration |
|---|---|---|
| Local | SQLite | `DATABASE_URL=sqlite:///db.sqlite3` or explicit SQLite settings |
| Test | SQLite or isolated PostgreSQL optional | Separate database name and in-memory SQLite only for unit tests |
| Production | PostgreSQL | `DATABASE_URL=postgresql://...` plus SSL mode and secret-driven connection settings |

- Joel owns environment/database settings integration and startup secret validation.
- The ORM must not contain SQLite-only or PostgreSQL-only fields in portable models.
- Use Django migrations for both engines; use PostgreSQL-specific operations only behind explicit migrations and engine checks.
- Enforce `CONN_MAX_AGE` and connection limits as deployment settings, not model behavior.
- Store no database credentials in source. Production startup must fail closed for missing/weak secrets and a missing PostgreSQL configuration.
- SQLite migrations and tests must run PRAGMA foreign keys through Django's SQLite backend.
- PostgreSQL production uses a least-privilege application role. DDL/migrations use a separate deployment role or migration step where hosting permits.

## Entity Model

<!-- mermaid-checked: every attribute is `<type> <name> [<key>] ["<description>"]` with at most one of PK/FK/UK, no \n in descriptions, no {} in descriptions, every relationship label is double-quoted -->
```mermaid
erDiagram
    User ||--|| Profile : "has"
    User ||--o{ Booking : "owns"
    User ||--o{ Review : "writes"
    Profile ||--o| AvatarAsset : "has"
    Flight ||--o{ Booking : "is for"
    Flight ||--o{ Review : "receives"
    Booking ||--o{ Passenger : "contains"
    Booking ||--o| BoardingPass : "has"
    User ||--o{ AuditEvent : "actor"
    User {
        uuid id PK
        string username UK
        string email UK
        string password
        bool isStaff
        bool isActive
        datetime dateJoined
    }
    Profile {
        uuid id PK
        uuid userId FK
        string displayName
        string phone
        datetime updatedAt
    }
    Flight {
        uuid id PK
        string flightNumber
        string origin
        string destination
        datetime departTime
        datetime arriveTime
        decimal price
        int seatsAvailable
        int version
        string aircraft
        datetime createdAt
    }
    Booking {
        uuid id PK
        uuid ownerId FK
        uuid flightId FK
        string bookingCode UK
        decimal totalPrice
        string status
        datetime createdAt
        datetime updatedAt
    }
    Passenger {
        uuid id PK
        uuid bookingId FK
        string fullName
        string passportRef
        string seat
    }
    Review {
        uuid id PK
        uuid flightId FK
        uuid userId FK
        int rating
        string text
        datetime createdAt
    }
    AvatarAsset {
        uuid id PK
        uuid profileId FK
        string storageName UK
        string contentType
        int byteSize
        string sha256
        datetime createdAt
    }
    BoardingPass {
        uuid id PK
        uuid bookingId FK
        string storageName UK
        string contentType
        int byteSize
        string sha256
        datetime issuedAt
    }
    AuditEvent {
        uuid id PK
        uuid actorId FK
        string action
        string targetType
        uuid targetId
        datetime createdAt
    }
```

## Model Details and Constraints

### User and profile
- Implement a custom `accounts.User` extending Django's `AbstractUser` from initial migrations; password values remain Django password-hasher output only.
- Use UUID primary keys for new domain records. This keeps public URLs less implementation-coupled while integer/UUID exposure is still an API contract choice.
- User email and username are unique case-insensitively at the application/API boundary; database storage remains portable with `unique` constraints and normalized lowercase fields if used.
- `Profile.user` is `OneToOneField`, `CASCADE`, and server-owned.
- `is_staff` is the only staff authorization source; staff actions must not accept a role or ownership field from request payloads.

### Flight
- `flight_number`, normalized uppercase IATA-style search values, origin, destination, departure/arrival, price, capacity, `seats_available`, aircraft, and audit timestamps.
- Add `CheckConstraint`: `seats_available >= 0`, `seats_available <= capacity`, `arrival >= departure`, and non-negative `price`.
- Add unique constraint for flight number plus departure timestamp, avoiding accidental duplicate inventory records.
- Indexes: `(origin, destination, depart_time)`, `depart_time`, and `flight_number`.
- Search uses a bounded, allowlisted airport-code serializer and indexed exact filters; no free-form SQL or raw query construction.

### Booking
- `owner` is a non-null FK to `User`; `flight` is a non-null FK to `Flight`; both are server-set.
- `booking_code` is server-generated with a unique constraint.
- `status` is a constrained Django `TextChoices` value. The initial target states need `PENDING`, `CONFIRMED`, and `CANCELLED`; no free-form state transitions.
- `CheckConstraint`: `total_price >= 0`.
- Indexes: `(owner, status, created_at)`, `(flight, status)`, and unique `booking_code`.
- Booking creation and cancellation use `transaction.atomic()`, flight `select_for_update()`, and `F()`/instance locking. No cancellation endpoint may set a booking's owner or flight.

### Passenger
- Passenger belongs to one booking with `CASCADE`.
- `passport_ref` stores an opaque/encrypted reference, not a raw passport number or upload filename. Field-level application encryption or a secret-vault mapping is required before storing real passport data; the target must not imply database encryption when none is configured.
- Add nonblank validation and bounded lengths in serializers/models. Index `(booking)`.

### Review
- `owner` and `flight` FKs are non-null. Unique constraint `(flight, owner)` prevents duplicate owner reviews unless product requirements intentionally relax it later.
- Rating check `1 <= rating <= 5`.
- Text length is bounded; input storage is plain text. Rating/text are server-validated.
- Index `(flight, created_at)` and `(owner, flight)`.

### Avatar and boarding pass files
- Store file metadata and opaque generated object names, never an arbitrary URL or path.
- `storage_name` has a unique constraint and is populated by a server-generated UUID plus allowlisted extension.
- `content_type`, size, and SHA-256 are persisted for integrity and verification.
- Avatar is one optional asset per profile. The target implementation may replace one asset atomically.
- Boarding pass is one optional asset per booking. Staff or owner authorization occurs in views; database rows never embed an access control decision supplied by the client.
- Physical media belongs on private storage. PostgreSQL stores only metadata, not file bytes.

### Audit event
- Implement append-oriented audit records for authentication failures/successes, staff/admin actions, booking state changes, upload replacements, and pass downloads.
- Required fields: actor (nullable for unauthenticated events), action, target type/id, timestamp, and request correlation ID if available.
- Never store passwords, session keys, CSRF tokens, raw headers, or secrets.
- Apply indexes `(actor, created_at)`, `(target_type, target_id)`, and `(created_at)`.
- Audit retention/deletion is operational policy, not a user-controlled API action.

## Index and Query Plan
- All FK columns receive ORM indexes unless the database/backend already creates one.
- Owner-scoped queries start with `owner_id` and status/time filters.
- Flight detail uses `select_related("...")` rather than collection lookups where applicable.
- Booking detail loads passengers and pass with `prefetch_related` or targeted joins.
- Flight review lists use `(flight, created_at)` and pagination.
- Prohibit unbounded list/search endpoints; public inventory and booking lists use pagination.
- Add PostgreSQL `pg_stat_statements`/EXPLAIN review to release validation, but do not add backend-specific SQL to portable application queries.

## Migration Strategy

### Migration phases
1. **Bootstrap**: create Django project/apps and initial migrations for custom `User`, `Profile`, `Flight`, `Booking`, `Passenger`, `Review`, `AvatarAsset`, `BoardingPass`, and `AuditEvent`.
2. **Schema stabilization**: create constraints and indexes in the same migration as initial schema where possible. Run `migrate`, `migrate --plan`, and constraint checks on SQLite and PostgreSQL.
3. **Additive evolution**: future model changes use nullable/new-table phases before backfill and non-null/constraint phases.
4. **Backfill and validate**: run one data migration using deterministic batching and report old/new counts. Never add `.update()` logic that silently overwrites null/invalid owner data.
5. **Contract phase**: remove old fields only after application and migration compatibility are verified.

### Reversible migrations
- Schema migrations must document reverse operations.
- Data migrations must have an explicit reverse where data cannot be reconstructed or where it is unsafe to reverse; otherwise mark `RunPython.noop` and explain why.
- Generated names, UUID fields, and audit rows must not be reversed by deleting unrelated application data.

### Irreversible or risky operations
- Dropping `Passenger.passport_ref`, changing it from raw text to encrypted storage, or narrowing text/number fields is irreversible without a verified data/backout copy.
- Adding a not-null owner/flight constraint can reject legacy or fixture rows. It requires a preflight orphan/invalid-row query and an additive backfill.
- Tightening unique constraints on reviews or booking codes can fail if duplicates exist; preflight de-duplicate or reject deployment.
- Switching PK types is a high-risk multi-app migration and is prohibited after shared contract implementation.
- `CASCADE` deletion of a profile or booking must be tested for unintended secondary data loss; staff deletion workflows must require the narrowest policy.

### Backward compatibility assumptions
- Initial rewrite has no legacy MongoDB records, so no automatic Mongo-to-SQL data migration is approved.
- If approved import tooling is later introduced, it must be owner-reviewed, idempotent, batch-based, and dry-run before write.
- Old application deployments may run against a new schema only when changes are additive. Contract migrations require a deployment window and application rollout ordering.
- Migration scripts must not depend on import of application models in ways that make historical migrations nondeterministic.

## Verification

- Run `python manage.py makemigrations --check --dry-run`.
- Run `python manage.py migrate --noinput`.
- Run migration reversibility tests where applicable and inspect `migrate --plan`.
- Use Django `CheckConstraint`, unique constraints, FK enforcement, and migration SQL inspection.
- Test SQLite and PostgreSQL migrations separately in supported environments.
- Test:
  - user/profile/avatar ownership;
  - cross-owner booking and pass access;
  - unique booking codes and review uniqueness;
  - flight inventory constraints and atomic booking/cancel transactions;
  - orphan prevention and cascade behavior;
  - sensitive passport/audit fields are not exposed;
  - pagination and query counts for owner, flight, and review lists.

## Deliverables for Downstream Roles

- `architect/t7`: model names and keys, route/serializer model mapping, and UUID/public-ID decision.
- `Alna`: custom user, profile, booking, passenger, auth/session, inventory locking, and owner authorization.
- `Abin`: review, search, avatar metadata, and private file serving constraints.
- `Joel`: database environment settings, PostgreSQL production role/SSL settings, SQLite local settings, audit hooks, and private media infrastructure.
- `security`: validate constraints, PII controls, no public file storage, no secret exposure, and audit coverage.
- `teamlead/tester`: migration and behavioral test matrix.

## Test Results
- Command: no implementation/test suite exists in this design phase.
- Passed: 0
- Failed: 0
- Skipped: 0
- Note: migration and constraint tests are planned downstream; this artifact contains no executable schema code.
