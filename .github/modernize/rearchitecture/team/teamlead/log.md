## [t1] Established the secure rewrite constitution and owner guardrails
- Source/target context shows a zero-file target rewrite and a read-only Node.js reference; the implementation scope remains Django/DRF.
- Decisions: Django session + CSRF authentication, SQLite local, PostgreSQL production, and a separate implementation contract before parallel coding.
- Wrong assumptions: none; existing board and clarification answers were authoritative context because context.md and decisions.md did not exist.
- Reusable pattern: keep exploit/vulnerability labels as defensive ownership domains, not reproduction instructions or payload requirements.
- Learnings consumed: (none)

## [t6] Defined targeted Django/DRF security and runtime test strategy
- Architecture evidence defines nine API units; use DRF `APIClient` with enforced CSRF checks for authenticated unsafe requests and cross-user fixtures for ownership checks.
- The source reference has no test files and no canonical test script; the target has no Django scaffold. Set `python manage.py test` as the required canonical command after scaffold, rather than inventing a passing baseline.
- Docker CLI exists but its daemon is unavailable in this environment; local SQLite is a fallback only and does not establish PostgreSQL compatibility.
- API-only scope makes Playwright/browser testing unnecessary; still require a live startup/health check and endpoint validation.
- Security dependency `artifacts/t5-security.md` was absent; proceeded from direct user requirements and architecture contracts and notified security for alignment.
- Learnings consumed: [teamlead/constitution-owner-boundaries]
