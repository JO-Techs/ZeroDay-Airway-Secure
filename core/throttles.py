import hashlib

from django.core.cache import cache
from rest_framework.throttling import UserRateThrottle


class BookingCreateThrottle(UserRateThrottle):
    scope = "booking_create"


class CheckoutSessionThrottle(UserRateThrottle):
    scope = "checkout_session"


def allow_form_attempt(request, *, scope, limit, window_seconds):
    client = request.META.get("REMOTE_ADDR", "unknown")
    key = hashlib.sha256(f"{scope}:{client}".encode("utf-8")).hexdigest()
    cache_key = f"form-throttle:{scope}:{key}"
    if cache.add(cache_key, 1, timeout=window_seconds):
        return True
    try:
        return cache.incr(cache_key) <= limit
    except ValueError:
        return cache.add(cache_key, 1, timeout=window_seconds)
