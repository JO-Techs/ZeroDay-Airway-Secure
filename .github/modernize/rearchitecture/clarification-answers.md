---
schema: clarification-answers/v1
status: submitted
generated_at: "2026-11-22T18:13:02.667Z"
scope: [backend, generic]
questions_file: clarification-questions.json
---

# Rearchitecture Clarification Answers

## ⚙️ Backend

- **B1** Which Django and Django REST Framework versions should be pinned? You specified Django REST Framework but not versions. Choose a mutually compatible supported pair at implementation time, specify exact versions, or provide another target.
  - answer: Choose mutually compatible supported stable releases during implementation
  - source: user
- **B2** How strictly should the new REST API preserve the reference application's routes, payloads, and status codes? You asked to preserve major capabilities but did not specify wire-level compatibility.
  - answer: can break
  - source: user
- **B3** What should happen to existing persistent data when creating the secure application? If undecided, defer schema and migration choices until reference analysis.
  - answer: data is not a concern just take the concept and create a secure version with whichever is the best method.
  - source: user
- **B4** Do you have a required authentication mechanism or identity provider? Otherwise, the team can analyze the reference and select a secure DRF-compatible mechanism.
  - answer: Django sessions with CSRF protection
  - source: user
- **B5** Are there latency, throughput, or availability targets to preserve? Otherwise use the current production baseline and avoid regression.
  - answer: match current production baseline; no regression
  - source: user

## 📋 General

- **G1** Confirm that success means the secure API covers the named major domain capabilities and that each introduced security guarantee is implemented and tested.
  - answer: Secure feature parity with targeted security tests
  - source: user
- **G2** Confirm these scope boundaries or add exclusions: do not modify the source reference; do not add a frontend unless acceptance requires one; do not reproduce vulnerable behavior.
  - answer: create a complete web app in django, just inherit the concept from vulnerable webapp
  - source: user
- **G3** How should existing tests be handled? The target starts with no source files, but the reference may have tests. Choose a policy for the migrated implementation.
  - answer: can rewrite
  - source: user
- **G4** Confirm the secure rewrite target directory. The supplied target path is preselected; do not change the read-only source repository.
  - answer: C:\Users\joelt\Development\ZeroDay-Airway-Secure
  - source: user
- **G5** Confirm or edit these additional security and ownership requirements: preserve the Joel/Alna/Abin ownership split; establish shared model/API contract before parallel implementation; secure defaults and environment secret validation; least privilege and object-level authorization; strict validation, safe password hashing, and rate limiting; transport/header and restrictive CORS/CSRF controls suited to auth; no debug/error/secret leaks; safe upload/download; disable arbitrary outbound URL fetching or constrain it with robust allowlisting/SSRF defenses; audit relevant admin activity; test every claimed security guarantee; provide setup docs and a secret-free env example; do not commit.
  - answer: Preserve the Joel/Alna/Abin ownership split; establish shared model/API contract before parallel implementation; secure defaults and environment secret validation; least privilege and object-level authorization; strict validation, safe password hashing, and rate limiting; transport/header and restrictive CORS/CSRF controls suited to auth; no debug/error/secret leaks; safe upload/download; disable arbitrary outbound URL fetching or constrain it with robust allowlisting/SSRF defenses; audit relevant admin activity; test every claimed security guarantee; provide setup docs and a secret-free env example; do not commit.
  - source: user
