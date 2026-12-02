from django.contrib.auth.signals import user_logged_in, user_logged_out
from django.dispatch import receiver

from accounts.models import Profile
from accounts.security_tokens import session_key_digest


@receiver(user_logged_in, dispatch_uid="accounts.bind_latest_session")
def bind_latest_session(sender, request, user, **kwargs):
    session_key = request.session.session_key if request is not None else None
    if not session_key:
        return
    Profile.objects.update_or_create(
        user=user,
        defaults={
            "active_session_hash": session_key_digest(session_key),
            "checkout_token_hash": "",
            "checkout_expires_at": None,
        },
    )


@receiver(user_logged_out, dispatch_uid="accounts.clear_latest_session")
def clear_latest_session(sender, request, user, **kwargs):
    if request is None or user is None or not user.is_authenticated:
        return
    session_key = request.session.session_key
    if not session_key:
        return
    Profile.objects.filter(
        user=user,
        active_session_hash=session_key_digest(session_key),
    ).update(
        active_session_hash="",
        checkout_token_hash="",
        checkout_expires_at=None,
    )
