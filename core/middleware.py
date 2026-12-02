import ipaddress

from django.conf import settings
from django.contrib.auth import logout
from django.contrib.auth.views import redirect_to_login
from django.http import HttpResponse, HttpResponseForbidden, JsonResponse

from accounts.models import Profile
from accounts.security_tokens import session_key_digest


class SingleActiveSessionMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = request.user
        if not user.is_authenticated:
            return self.get_response(request)

        session_key = request.session.session_key
        if not session_key:
            logout(request)
            return self._expired_response(request)

        profile, _ = Profile.objects.get_or_create(user=user)
        profile_query = Profile.objects.filter(pk=profile.pk)
        active_hash = profile_query.values_list("active_session_hash", flat=True).get()
        request_hash = session_key_digest(session_key)
        if not active_hash:
            bound = profile_query.filter(active_session_hash="").update(active_session_hash=request_hash)
            if bound:
                return self.get_response(request)
            active_hash = profile_query.values_list("active_session_hash", flat=True).get()

        if active_hash != request_hash:
            logout(request)
            return self._expired_response(request)
        return self.get_response(request)

    @staticmethod
    def _expired_response(request):
        if request.path.startswith("/api/"):
            return JsonResponse(
                {"detail": "This account was signed in elsewhere. Please log in again."},
                status=401,
            )
        return redirect_to_login(request.get_full_path(), settings.LOGIN_URL)


class AdminIPAllowlistMiddleware:
    protected_prefixes = ("/admin/", "/django-admin/", "/api/admin/")

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if settings.ADMIN_IP_ALLOWLIST and request.path.startswith(self.protected_prefixes):
            try:
                address = ipaddress.ip_address(request.META.get("REMOTE_ADDR", ""))
            except ValueError:
                return HttpResponseForbidden("Administrative access is restricted.")
            if not any(address in network for network in settings.ADMIN_IP_ALLOWLIST):
                return HttpResponseForbidden("Administrative access is restricted.")
        return self.get_response(request)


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
