# Security Boundary Review Criteria

One-sentence description: Security acceptance for this rewrite requires source-mapped boundaries, owner-scoped review, and test evidence for every claimed control.

## What Happened

Task t5 established the cross-cutting review contract for ZeroDay-Airway-Secure from t2 architecture and migration artifacts plus the ratified constitution.

## Takeaway

- Session-authenticated unsafe requests require CSRF tests and production secure-cookie checks.
- Object access, avatar/boarding-pass downloads, booking transitions, and admin actions require direct-object authorization tests.
- Arbitrary outbound URL fetching is prohibited unless a later contract introduces a separately reviewed allowlisted implementation.
- A security claim is complete only when implementation evidence and targeted tests are present.
- Keep security findings and review criteria separate from named-owner implementation work.

## History

- 2026-11-22 (ZeroDay-Airway-Secure/t5): initial
