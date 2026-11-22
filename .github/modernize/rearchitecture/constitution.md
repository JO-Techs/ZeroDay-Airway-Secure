<!--
Sync Impact Report
- Version change: none -> 1.0.0
- Modified principles: none
- Added sections: owner boundaries, secure rewrite requirements, development workflow, governance
- Removed sections: none
- Templates requiring updates:
  - ✅ constitution.md created from the provided constitution template
  - ⚠ .github/modernize/rearchitecture/plan.md pending architect/PM/DBA/security/teamlead upstream artifacts (t2-t7)
  - ⚠ implementation task plan pending t8
- Follow-up TODO: Pin exact mutually compatible supported Django and DRF versions during implementation.
-->

# ZeroDay Airway Secure Constitution

## Migration Mode

**Mode**: REWRITE

**Justification**: The secure application will be a fresh Django REST Framework implementation in the separate target repository. The read-only reference repository supplies concepts and major capabilities only; legacy source, payloads, vulnerable behavior, and exploitable reproduction paths MUST NOT be copied or reproduced.

## Core Principles

### I. Secure by Default

The implementation MUST use production-safe defaults: environment-based configuration, validated secrets, no debug mode in production, secure cookies and transport settings in production, restrictive CORS, CSRF enforcement for unsafe session-authenticated requests, and safe error responses that never expose stack traces or secrets. Database settings MUST use SQLite locally and PostgreSQL in production.

### II. Least Privilege and Object Ownership

Every data access and state change MUST enforce authentication and the narrowest authorization appropriate to the actor. Object-level checks MUST prevent one account from reading or changing another user's profile, booking, review, avatar, or boarding pass. Django admin access MUST remain staff-only and be logged for relevant administrative actions.

### III. Strict Input and State-Change Protection

All APIs MUST use strict serializers and explicit validation. Passwords MUST use Django's safe password hashers and protected account flows. Unsafe methods MUST be CSRF-protected under session authentication and abuse-limited where indicated. Search, review, upload, and download inputs MUST reject unsafe or out-of-scope content.

### IV. Safe Upload, Download, and Outbound Access

Avatar and file handling MUST enforce allowlisted content types and sizes, safe storage names, and authorized downloads. Arbitrary outbound URL import MUST be disabled. If a future import feature is needed, it MUST use a fixed allowlist plus DNS/IP rebinding, redirect, and private-network defenses.

### V. Testable Security Guarantees

No security control may be claimed unless implementation and targeted tests demonstrate it. Critical tests MUST cover CSRF enforcement, unauthenticated access, cross-object authorization, password hashing behavior, throttling, search/review validation, upload/download restrictions, secret-free configuration, and relevant admin/audit behavior.

### VI. Shared Contract Before Parallel Work

Architect and DBA work MUST establish and record a shared model/API contract before Alna, Abin, and Joel start implementation. Parallel owners MUST edit only their owned modules and shared contract files through coordinated changes. The implementation plan MUST include exact dependencies and owner boundaries.

### VII. Read-Only Source and Defensible Evidence

The reference repository is read-only. Implementation tasks MUST describe behavior and security goals without source exploit payloads or vulnerable reproduction instructions. Source findings may be referenced by route/domain and source location for analysis, but MUST NOT become rewrite targets merely because a file appears in discovery.

## Target Technology Stack

| Component | Target Version | Notes |
|-----------|---------------|-------|
| Python | 3.12 or a mutually compatible supported stable release | Implementation MUST record the interpreter actually used |
| Django | Exact supported stable version to be pinned during implementation | Runtime dependencies MUST be frozen |
| Django REST Framework | Exact version mutually compatible with the pinned Django | Runtime dependencies MUST be frozen |
| Authentication | Django session authentication with CSRF | Unsafe DRF requests MUST enforce CSRF |
| Local database | SQLite | Development and tests only |
| Production database | PostgreSQL | Required through environment configuration |
| File storage | Django media storage with restrictive validation | No unrestricted public serving |
| API | JSON REST | Django template UI is not required |

## Owner and Work-Space Guardrails

The ownership split from `docs/TASK_SPLIT.md` is binding for the secure rewrite:

| Owner | Named areas | Exclusive implementation ownership |
|------|-------------|-----------------------------------|
| Joel | Scaffold/infrastructure/docs and VULN-09/10 | Platform settings, environment validation, Docker and setup docs, safe admin/config handling, audit hooks, outbound URL/SSRF defenses |
| Alna | VULN-01/04/05/08 | Authentication and password flows, login abuse throttling, booking ownership and authorization, and protection of state-changing operations |
| Abin | VULN-02/03/06/07 | Review and search input safety, avatar/file upload validation, and authorized secure downloads |

Cross-owner rules:

- Shared models, serializers, URLs, and settings MUST be declared in an implementation contract before parallel coding.
- A shared contract change MUST be reviewed by the affected owners and recorded in the implementation artifact.
- Each owner MUST add tests inside its named boundary and add no vulnerable demonstration endpoint or exploit payload.
- Joel MAY integrate shared settings and infrastructure but MUST not implement Alna or Abin domain rules independently.
- Alna and Abin MUST consume shared authorization and validation contracts rather than weakening them in domain modules.
- Joel MUST review each integration surface, but ownership of a change remains with the named domain owner.

## Security and Domain Requirements

- Preserve major capabilities: flights and search, flight details, accounts, profiles, bookings, reviews, avatar handling, boarding pass access, admin capabilities, and health status.
- The API MUST run with `DEBUG=False` by default and reject production startup with missing or weak required secrets.
- Production cookies MUST be secure and HttpOnly as applicable; session cookie names and SameSite policy MUST be explicitly configured.
- CORS MUST be deny-by-default and may include only explicit configured origins.
- Production transport MUST enforce HTTPS with HSTS and secure redirect/cookie settings.
- Error responses MUST use DRF/API problem semantics appropriate to the status without leaking internals.
- Relevant authentication, authorization, admin, and booking-state events MUST be auditable without logging passwords or secrets.
- The no-frontend rule remains active unless explicit acceptance later requires UI assets.
- No commit is allowed for implementation work unless an explicit later instruction changes this task's scope.

## Development Workflow

1. Architect and PM MUST deliver source-grounded architecture and feature artifacts before t8 planning.
2. DBA and security MUST define data/API constraints and security boundaries before implementation.
3. Teamlead MUST produce a dependency-ordered plan with one independently executable task per owner boundary.
4. Implementation MUST follow the shared contract and use the owner/task split above.
5. Tests MUST accompany implementation; a control with no passing targeted test is incomplete.
6. The tester or designated runtime validator MUST run startup, API, CSRF, authorization, and module-specific checks.

## Governance

This constitution supersedes informal implementation conventions. Amendments require an architecture or governance reason, a documented version bump, and propagation to the implementation plan and task breakdown.

- MAJOR: remove or redefine a principle or security/ownership boundary.
- MINOR: add a principle or materially expand mandatory guidance.
- PATCH: clarify wording or correct non-semantic errors.

Compliance MUST be checked through artifact traceability and targeted test evidence. Any HIGH or CRITICAL constitution violation is a gate FAIL.

**Version**: 1.0.0 | **Ratified**: 2026-11-22 | **Last Amended**: 2026-11-22
