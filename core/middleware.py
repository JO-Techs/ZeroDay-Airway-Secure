class SecurityHeadersMiddleware:
    """Set a restrictive same-origin policy for the server-rendered app and API."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if request.path.startswith("/django-admin/"):
            # Django's built-in staff UI contains inline initialization scripts/styles.
            # Keep its compatibility exception confined to that authenticated path.
            policy = (
                "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
                "script-src 'self' 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'; "
                "base-uri 'self'; object-src 'none'"
            )
        else:
            policy = (
                "default-src 'self'; img-src 'self' data:; style-src 'self'; "
                "form-action 'self'; frame-ancestors 'none'; base-uri 'self'; object-src 'none'"
            )
        response.setdefault(
            "Content-Security-Policy",
            policy,
        )
        response.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        response.setdefault("Cache-Control", "no-store" if request.path.startswith("/api/") else "private")
        return response
