# Django REST Rewrite Boundaries

Separate implementation units and the source read-only boundary keep this rewrite evidence-grounded.

## What Happened

For ZeroDay Airway Secure task t2, the source was a Node/Express/EJS/Mongo application while the target was an empty secure-rewrite repository. Architecture artifacts mapped externally triggerable domains and deliberately omitted legacy vulnerable behavior.

## Takeaway

- Treat source anchors as discovery evidence, never as rewrite targets.
- Use `migration_boundary.yaml::must_rewrite` as implementation scope.
- Define fresh DRF route contracts, session/CSRF authentication, and data ownership before three-owner implementation.
- Keep Joel/Alna/Abin ownership in every implementation navigation artifact.

## History

- 2026-11-22 (ZeroDay-Airway-Secure/t2): initial source-grounded Django REST rewrite boundary.
