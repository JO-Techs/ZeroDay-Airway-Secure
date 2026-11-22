## User Input

Implement a secure Django REST Framework version of the application in `C:\Users\joelt\Development\ZeroDay-Airway-Secure`, using `C:\Users\joelt\Development\ZeroDay-Airways` as read-only behavior/feature reference. Do NOT edit the vulnerable source repo. This is defensive secure development only; never reproduce its exploitable behaviors or include exploit payloads.

The source `docs/TASK_SPLIT.md` explicitly assigns these same three people; preserve that ownership in the new repo's task/docs:
- Joel: scaffold/infrastructure/docs and VULN-09/10 areas (platform security configuration, safe admin/config handling, eliminate arbitrary URL fetching/SSRF).
- Alna: VULN-01/04/05/08 areas (authentication, password protection, abuse throttling, booking authorization/ownership, protection for state changes).
- Abin: VULN-02/03/06/07 areas (review and search input safety, safe file upload/download).

User requested the work be divided among these three, not all implemented as one undifferentiated task. Create a clear owner/task split in the secure repo, and implement in distinct, coordinated boundaries. Start by inspecting the reference's architecture, routes/controllers/data behavior and the target repo. Establish a shared project/model/API contract before parallel implementation; avoid conflicting edits. A Django REST API may replace the EJS UI, but preserve major domain capabilities: flights/search/details, accounts, bookings, profiles, reviews, avatar handling, boarding pass access, admin capabilities, health endpoint. Choose and document secure defaults. The user's scope says heavy security: secure-by-default Django/DRF settings, secret/env validation, least privilege and per-object authorization, strict serializers/validation, safe password hashing and rate limits, secure transport/header settings, restrictive CORS/CSRF policy appropriate to the auth mechanism, no debug/error/secret leaks, secure upload/download handling, outbound URL import disabled or fixed-allowlisted with robust SSRF defenses, audit relevant admin activity, and tests for introduced security guarantees. Do not claim a control exists without implementing and testing it. Avoid adding frontend unless existing acceptance requires it.

Follow the loaded `analyzing-architecture` skill in this session: produce required architecture artifacts at `.github/modernize/rearchitecture/artifacts/` with all mandatory global and per-unit files, including implementation index, project-structure.md, tech-stack.md, data-model.md when entities exist; apply its self-checks. Keep artifacts concise and source-grounded. They should support the ownership split and must not turn source anchors into rewrite scope.

Implement as much of the working DRF API as feasible without turning this into a vulnerable training app. Add setup docs, environment example (no real secrets), and targeted tests. Validate using the smallest relevant test/build commands, report exactly what passed and any remaining scoped work. Do not commit. Leave preexisting target changes intact (initial target contained only README.md, but recheck before editing).

Follow-up decision: User selected Django session + CSRF authentication, and SQLite locally / PostgreSQL for production. Continue the same implementation task with those decisions; no further clarification gate needed. Ensure unsafe session-authenticated DRF requests enforce CSRF, secure cookies in production, and environment-specific DB settings.

**Project started**: 2026-11-22T18:03:38Z

## Tasks

### Phase: Project Guardrails 📌 619cf87
- ✅ t1 [teamlead] Set project constitution and three-owner security guardrails (2026-11-22T18:13:55Z→2026-11-22T18:21:05Z, 7m 10s)

### Phase: Source Analysis
- ✅ t2 [architect] Analyze read-only source and target; produce required architecture artifacts (2026-11-22T18:28:52Z→2026-11-22T18:35:11Z, 6m 19s) [deps: t1]
- ❌ t3 [pm] Inventory routes, features, user flows, and acceptance criteria (user-authorized bypass: no usable inventory result; use t2 source-grounded unit artifacts) [deps: t1]

### Phase: Foundation Design
- ✅ t4 [dba] Design data model and migration strategy for SQLite local / PostgreSQL production (2026-11-22T18:38:16Z→2026-11-22T18:40:51Z, 2m 35s) [deps: t2]
- ✅ t5 [security] Establish security boundaries and review criteria for the target (2026-11-22T18:38:16Z→2026-11-22T18:40:29Z, 2m 13s) [deps: t2]
- ❌ failed[findings] t6 [teamlead] Define targeted security and runtime test strategy (HIGH: security input t5-security.md was reported absent at dispatch; now available; must remediate and rerun) [deps: t2, t5, t6.1]
- 🔄 t6.1 [security] Add explicit mapping from t5 security criteria to test assertions for strategy author (dispatched 2026-11-22T18:47:40Z) [deps: t5]


### Phase: API & System Design
- 🔄 t7 [architect] Design secure DRF architecture and shared API/model contract (dispatched 2026-11-22T18:47:40Z) [deps: t2, t4, t5]


### Phase: Implementation Plan
- ⏳ t8 [teamlead] Create dependency-ordered implementation plan split across Joel, Alna, and Abin [deps: t4, t5, t6, t7]

### Phase: Plan Quality Gate
- ❌ t9 [teamlead] Validate owner split, plan coverage, traceability, and test strategy (user-authorized bypass of planning gate) [deps: t8, t6]

⏳ [Execute + Validate phases — pending deep planning completion]








