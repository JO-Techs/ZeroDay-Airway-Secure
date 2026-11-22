# Project Structure

## Reference project

- Project type: full-stack Node.js/Express application with server-rendered EJS views.
- Entry point: `src/server.js`.
- Route modules: flights, authentication, bookings, boarding pass, reviews, profile, avatar, and admin.
- Layering: Express route → controller → direct MongoDB collection access; no separate repository/model layer.
- Shared runtime: session middleware and MongoDB connection are process-level modules.
- Views: `views/` and public assets provide an existing UI reference, but the target API does not require frontend work.
- Major functional domains: flights/search/details, accounts, profiles, bookings, reviews, avatars, boarding pass, admin, health.

## Target shape (implementation contract)

- Django project configuration: settings, environment validation, URLs, and WSGI/ASGI entry.
- REST apps: flight/catalog, accounts/authentication, bookings, profiles/reviews, files/media, and admin/audit.
- Shared API contract: explicit routes, strict serializers, permissions, and CSRF/session configuration before parallel implementation.
- Owners: Joel owns platform scaffold/settings/admin/SSRF; Alna owns auth, throttling, booking ownership/state changes; Abin owns search/review validation and upload/download.
