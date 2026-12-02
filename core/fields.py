from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.db import models


_ENCRYPTED_PREFIX = "fernet:v1:"


def _ciphers():
    try:
        keys = (settings.PII_ENCRYPTION_KEY, *settings.PII_ENCRYPTION_PREVIOUS_KEYS)
        return tuple(Fernet(key.encode("ascii")) for key in keys)
    except (AttributeError, UnicodeEncodeError, ValueError) as exc:
        raise ImproperlyConfigured("PII encryption keys are missing or invalid.") from exc


def encrypt_pii(value):
    if value in (None, ""):
        return value
    encrypted = _ciphers()[0].encrypt(str(value).encode("utf-8")).decode("ascii")
    return f"{_ENCRYPTED_PREFIX}{encrypted}"


def decrypt_pii(value):
    if value in (None, ""):
        return value
    if not value.startswith(_ENCRYPTED_PREFIX):
        raise ImproperlyConfigured(
            "Plaintext PII found in an encrypted field; apply the PII encryption migration."
        )
    token = value[len(_ENCRYPTED_PREFIX):].encode("ascii")
    for cipher in _ciphers():
        try:
            return cipher.decrypt(token).decode("utf-8")
        except InvalidToken:
            continue
        except UnicodeDecodeError as exc:
            raise ImproperlyConfigured("PII decryption returned invalid text.") from exc
    raise ImproperlyConfigured("PII decryption failed; verify the configured encryption keys.")


class EncryptedTextField(models.TextField):
    def get_prep_value(self, value):
        return encrypt_pii(super().get_prep_value(value))

    def from_db_value(self, value, expression, connection):
        return decrypt_pii(value)

    def get_lookup(self, lookup_name):
        if lookup_name not in {"isnull"}:
            return None
        return super().get_lookup(lookup_name)
