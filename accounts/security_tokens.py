import hashlib
import hmac

from django.conf import settings


def _keyed_digest(purpose, value):
    message = f"{purpose}\0{value}".encode("utf-8")
    return hmac.new(settings.SECRET_KEY.encode("utf-8"), message, hashlib.sha256).hexdigest()


def session_key_digest(session_key):
    return _keyed_digest("session", session_key)


def checkout_token_digest(token):
    return _keyed_digest("checkout", str(token))
