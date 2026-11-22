# Django Session Web API Boundaries

Keep the server-rendered Django UI and same-origin DRF API on shared domain services, session ownership, and explicit CSRF protection.

## What Happened

For ZeroDay-Airway-Secure task t10, both HTML forms and DRF endpoints were implemented in one app. API session authentication protects authenticated unsafe methods, but anonymous registration and login required explicit CSRF protection as well. Booking and avatar operations share service functions so the UI and API enforce the same validation, ownership, and persistence rules.

## Takeaway

- Use `SessionAuthentication` and Django CSRF middleware; add `csrf_protect` to anonymous unsafe API views.
- Expose a same-origin CSRF token bootstrap for non-template API clients while retaining HttpOnly cookies.
- Keep shared domain mutations in small service functions instead of duplicating them in HTML and API views.
- Store private uploads outside static/media serving, use generated names, and authorize reads at the route.
- Keep the implementation owner map explicit when several security workstreams share Django models or services.

## History

- 2026-11-23 (ZeroDay-Airway-Secure/t10): initial
