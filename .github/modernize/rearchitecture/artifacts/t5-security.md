# t5 — Security Boundaries and Review Criteria

## Scope and Goal

This document defines the non-negotiable security boundaries for the target Django REST Framework rewrite and the review evidence required before implementation claims are accepted. It is a defensive review specification, not a vulnerability reproduction or exploit guide.

The read-only reference repository is evidence only. Legacy source paths and source locations below identify behavior boundaries; they are not rewrite targets or payload examples.

## Upstream Artifacts Consumed

- `.github/modernize/rearchitecture/artifacts/architecture_index.md` — unit/API navigation and completion evidence.
- `.github/modernize/rearchitecture/artifacts/unit_graph.yaml` — units, dependencies, source anchors, and shared modules.
- `.github/modernize/rearchitecture/artifacts/wire_contracts.yaml` — target REST contracts and authentication/ownership expectations.
- `.github/modernize/rearchitecture/artifacts/shared_modules.yaml` — migration of auth middleware and database access.
- `.github/modernize/rearchitecture/artifacts/cross_unit_state.yaml` — session, avatar, and boarding-pass ownership flows.
- `.github/modernize/rearchitecture/artifacts/migration_boundary.yaml` — implementation scope.
- `.github/modernize/rearchitecture/constitution.md` — binding secure defaults and owner split.

## Evidence Mapping

- `architecture_index.md#authentication` and `wire_contracts.yaml#login-session` → session+CSRF, uniform login, password, and throttling review criteria.
- `cross_unit_state.yaml#authenticated-session` → default-deny authentication and object access criteria for all protected units.
- `cross_unit_state.yaml#profile-avatar-link` → server-owned avatar storage and self-only profile criteria.
- `cross_unit_state.yaml#booking-boarding-pass` → owner/staff boarding-pass and atomic booking cancellation criteria.
- `unit_graph.yaml#admin` and `wire_contracts.yaml#admin` → staff-only, secret-free, audited admin criteria.
- `constitution.md#secure-by-default` → platform settings, transport, cookies, CORS, secrets, and production database criteria.
- `constitution.md#owner-and-work-space-guardrails` → Joel/Alna/Abin implementation and review ownership.

## Global Security Boundary

### Authentication and Session Boundary

- Anonymous access is allowed only for public flight list/detail/search, public health, and explicitly documented registration/login endpoints.
- Every other route is deny-by-default and requires `IsAuthenticated` or an equally explicit staff permission.
- Django session authentication is the target auth mechanism. `SessionAuthentication` is mandatory for session-authenticated unsafe DRF requests, and CSRF enforcement must not be weakened for convenience.
- Login may accept one identity form, but it must return a uniform failure for unknown and invalid credentials. It must not reveal user existence or password validity.
- Login state must rotate the Django session key and logout must invalidate the server-side session.
- Password handling must use Django's configured password hasher; plaintext passwords, reversible password fields, or password values in responses/logs are prohibited.
- Login and registration abuse controls must use bounded, environment-independent tests for threshold behavior and must have a 429 or equivalent rate-limit response.

**Owner:** Alna. **Platform integration:** Joel; Joel must not implement domain authentication rules.

### Authorization and Object Boundary

- `request.user` and server-side roles are authoritative. Client-supplied owner, user ID, role, staff flag, or booking state must be ignored or rejected.
- Protected resources require both route-level authentication and object-level ownership or staff authorization.
- Cross-owner access defaults to `403` for authenticated object IDs unless data existence disclosure is intentionally prohibited; in that case the API must consistently return `404`.
- The chosen status must be stable within each unit and tested for direct-object requests and list filtering.
- Profile and avatar mutations apply only to `request.user`.
- Booking create/list/retrieve/cancel operations must filter or verify the persisted owner.
- Cancel and other state transitions must be atomic and reject invalid or already-terminal states with no partial write.
- Boarding-pass lookup must use the booking ID plus persisted owner/staff authorization; it must never accept a storage path or filename as the access key.
- Django admin routes and API dashboard operations require server-side staff status and relevant administrative audit logging.

**Owners:** Alna for auth, profile-adjacent state, and booking boundaries; Joel for staff/admin integration and audit hooks; Abin for review/flight and avatar object boundaries.

### Input and Search Boundary

- DRF serializers must use explicit fields and validators. Unknown fields must be rejected or ignored consistently according to the shared contract, never passed to ORM or storage APIs.
- Search origin/destination values must be bounded and validated against an explicit airport-code format; database expressions must remain parameterized and cannot use raw untrusted SQL.
- Review rating and text must be validated server-side with bounded lengths and no client-controlled owner or flight relation.
- Content returned to flight detail and review representations must be serialized, not rendered from executable markup.
- Pagination and result bounds must prevent unbounded reads.

**Owner:** Abin for review/search validation. **Contract coordination:** Architect/teamlead.

### Upload and Download Boundary

- Avatar uploads accept only a small allowlist of image content types and a fixed maximum byte size.
- Validation must inspect the complete upload bytes and expected image format, not just a file extension or client header.
- Storage names must be generated by the server and exclude user-provided paths, names, and separators.
- Upload failure must not replace or unlink the existing avatar.
- Avatar reads and boarding-pass downloads require authorization. Neither endpoint may serve a user-supplied absolute path or arbitrary relative path.
- Download responses must use safe `Content-Disposition` behavior and a narrow content type.
- Private storage and private media serving are preferred; public URL generation is prohibited unless explicitly designed and tested.

**Owner:** Abin for avatar and secure file serving; Alna for persisted owner rules used to authorize booking passes.

### Outbound Access and SSRF Boundary

- The target must have no arbitrary outbound URL-fetch route or feature.
- `urllib`, HTTP clients, and file import logic must not accept user-provided URL destinations.
- Joel's configuration boundary must disable/remain absent from URL-import behavior unless a future contract is approved.
- If such functionality is explicitly introduced later, it requires a fixed host allowlist, scheme allowlist, redirect denial or re-validation, DNS resolution validation, private/link-local/loopback/link-IP blocking, and timeout/size limits.

**Owner:** Joel. No domain owner may add an import endpoint as a convenience.

### Platform and Configuration Boundary

- Production startup must fail when required secrets or weak defaults are missing. `DEBUG=False` is the default.
- SQLite is permitted only for local/test environments. Production database configuration must use PostgreSQL and a validated environment value.
- Secure cookies in production require `HttpOnly` for session cookies, `Secure=True`, and an explicitly reviewed `SameSite` policy appropriate to session+CSRF.
- In production, HTTPS/HSTS/redirect settings must be enabled according to deployment termination; proxy trust must be explicit and narrow.
- CORS is deny-by-default with only explicit configured origins and no wildcard with credentials.
- Error responses must use DRF/API problem semantics and must not expose traceback, configuration, database strings, or secret values.
- Debug routes, secret reflection, and arbitrary configuration endpoints are absent.
- Audit relevant authentication, authorization, admin, and booking-state events without passwords, cookies, CSRF tokens, secret values, or full sensitive payloads.

**Owner:** Joel.

### Dependency and Supply Boundary

- Django and DRF versions must be pinned and mutually compatible in a frozen dependency file.
- CI/release review must record Python/Django/DRF versions and an available dependency vulnerability check before production acceptance.
- Findings must distinguish framework advisories, transitive advisories, and unverified assumptions. A dependency is not "secure" merely because no test failure occurred.

**Owner:** Joel for environment/dependency configuration; each implementation owner remains responsible for unit dependency imports.

## Severity and Escalation

| Severity | Definition | Required action |
|---|---|---|
| Critical | Authentication bypass, cross-owner arbitrary read/write/delete, arbitrary file execution, secret/admin/config exposure, or SSRF reaching internal services | Block implementation gate; notify all roles and coordinate an immediate fix through the owning role |
| High | Cross-owner denial inconsistency, CSRF gap on unsafe session request, account enumeration, weak password handling, unsafe upload serving, or production unsafe-cookie/startup behavior | No completion claim; block affected release and escalate to backend/Joel owner plus architect |
| Medium | Missing throttle bound, incomplete audit detail, weak search/review validation, or incomplete test for an otherwise implemented control | Mark scoped finding and require a targeted test/remediation task |
| Low | Hardening improvement or documentation ambiguity with no demonstrated security impact | Track and assign before final sign-off |

## Required Review Questions

For each changed unit:

1. Is the route explicitly anonymous or protected by authentication and the narrowest permission?
2. Is every object lookup scoped or checked against `request.user`/staff state?
3. Are unsafe methods CSRF-protected under session authentication?
4. Are all request fields declared, bounded, and validated before use?
5. Are owner and role fields server-set or server-derived rather than accepted from clients?
6. Can any failure disclose account, object, secret, traceback, path, or configuration information?
7. Are state changes atomic and repeat/cancel operations terminal-safe?
8. Does the implementation include a targeted test that would fail if the control disappeared?
9. Could an untrusted value reach SQL, storage, templates, shell, redirect, or outbound networking?
10. Does the implementation stay within the named owner boundary?

## Test Acceptance Matrix

| Security area | Required evidence | Owner |
|---|---|---|
| CSRF/session | Unsafe requests without/with valid CSRF return 403/200 as appropriate; login rotates session; logout invalidates session | Alna + Joel |
| Authentication | Registration/login/logout/status behavior; uniform invalid credential response; password hash not plaintext | Alna |
| Throttling | Bounded login/registration abuse returns 429 and reset behavior is testable | Alna |
| Booking ownership | Owner-only list/detail/cancel; cross-owner request returns the documented 403/404; cancel is atomic | Alna |
| Profile ownership | Other-user profile unavailable or not writable; immutable fields reject or are ignored | Alna |
| Review/search | Invalid rating/text/query rejected with 400; owner/flight server-set; bounded results | Abin |
| Upload | MIME/byte/size/type and extension matrix; failed upload retains prior avatar | Abin |
| Avatar/download | Only authorized requester can retrieve; generated names; no path traversal or arbitrary URL serving | Abin |
| Boarding pass | Owner/staff-only retrieval; unknown/cross-owner IDs do not expose file paths | Alna + Abin |
| Admin | Nonstaff 401/403 and no data; audit event emitted for relevant staff actions; no secrets | Joel |
| SSRF/config | No arbitrary URL route or fetch API; production startup rejects weak/missing required secrets | Joel |
| Transport/CORS/cookies | Tests or startup assertions for secure cookie flags, CORS deny-by-default, HSTS/HTTPS behavior, and DEBUG false | Joel |
| Health/errors | Secret-free 200/503 responses; no traceback/config/database/secret reflection | Joel |
| Database | SQLite in local/tests and PostgreSQL production configuration selection; migration startup behavior | Joel + DBA |
| Dependencies | Frozen versions plus vulnerability report/check with findings triaged | Joel |

## Owner Boundary Review

| Owner | Owns | Must not independently change |
|---|---|---|
| Joel | settings, environment validation, database environment selection, secure admin/audit integration, outbound access/SSRF defenses, infrastructure/docs | Alna authentication/domain rules or Abin review/upload validation |
| Alna | auth/password/session flows, throttling, profile-adjacent auth, booking ownership/state changes | Abin search/review/file rules or Joel platform settings |
| Abin | search/review validation, avatar upload byte/type/size/name checks, authorized avatar/download behavior | Alna authentication/booking rules or Joel platform settings |

A shared contract, model, serializer, permission, or URL change requires notification and review by every affected owner. The implementing owner retains its named domain boundary.

## Review Verdict Rules

- `PASS`: all applicable boundary checks have implementation evidence and targeted tests.
- `FAIL — BLOCKER`: Critical/High finding or absent evidence for a mandatory control.
- `FAIL — INCOMPLETE`: Medium finding or test gap that does not demonstrate a current exploitable state.
- `NOT ASSESSABLE`: required implementation, artifact, or test evidence is unavailable; it may not be treated as passing.

No security control may be described as complete solely by a settings line or code reading. Completion requires the passing evidence named in the test matrix.

## Test Results

- Execution: No runtime test suite is present in this foundation-design phase.
- Passed: 0
- Failed: 0
- Skipped: 0
- Scope: This task is a read-only security boundary and review-criteria artifact; implementation test execution belongs to later implementation/test tasks.
