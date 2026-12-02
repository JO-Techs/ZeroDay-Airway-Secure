import base64
import hashlib
import ipaddress
import os
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env", override=False)


def _env_bool(name, default=False):
    value = os.environ.get(name)
    if value is None:
        return default
    normalized = value.strip().lower()
    if normalized not in {"true", "false", "1", "0", "yes", "no"}:
        raise ImproperlyConfigured(f"{name} must be a boolean value.")
    return normalized in {"true", "1", "yes"}


def _required_secret():
    value = os.environ.get("DJANGO_SECRET_KEY", "")
    if (
        len(value) < 50
        or len(set(value)) < 16
        or value.lower().startswith(("django-insecure", "changeme", "replace-me"))
    ):
        raise ImproperlyConfigured(
            "Set DJANGO_SECRET_KEY to a randomly generated value of at least 50 characters and 16 distinct characters."
        )
    return value


APP_ENV = os.environ.get("APP_ENV", "production").strip().lower()
if APP_ENV not in {"development", "test", "production"}:
    raise ImproperlyConfigured("APP_ENV must be development, test, or production.")

SECRET_KEY = _required_secret()
DEBUG = _env_bool("DJANGO_DEBUG", False)
if APP_ENV == "production" and DEBUG:
    raise ImproperlyConfigured("DJANGO_DEBUG cannot be enabled in production.")

ALLOWED_HOSTS = [
    host.strip()
    for host in os.environ.get(
        "DJANGO_ALLOWED_HOSTS",
        "localhost,127.0.0.1,testserver" if APP_ENV != "production" else "",
    ).split(",")
    if host.strip()
]
if APP_ENV == "production" and not ALLOWED_HOSTS:
    raise ImproperlyConfigured("DJANGO_ALLOWED_HOSTS must be set in production.")
if APP_ENV == "production" and "*" in ALLOWED_HOSTS:
    raise ImproperlyConfigured("Wildcard hosts are not permitted in production.")

INSTALLED_APPS = [
    "config.admin.OTPAdminConfig",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django_otp",
    "django_otp.plugins.otp_totp",
    "rest_framework",
    "core.apps.CoreConfig",
    "accounts.apps.AccountsConfig",
    "flights.apps.FlightsConfig",
    "bookings.apps.BookingsConfig",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "core.middleware.SingleActiveSessionMiddleware",
    "django_otp.middleware.OTPMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "core.middleware.AdminIPAllowlistMiddleware",
    "core.middleware.SecurityHeadersMiddleware",
]

ROOT_URLCONF = "config.urls"
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"


def _database_settings():
    database_url = os.environ.get("DATABASE_URL", "").strip()
    if APP_ENV == "production":
        if not database_url:
            raise ImproperlyConfigured("DATABASE_URL must point to PostgreSQL in production.")
        parsed = urlparse(database_url)
        if (
            parsed.scheme not in {"postgres", "postgresql"}
            or not parsed.hostname
            or not parsed.path.strip("/")
            or not parsed.username
            or not parsed.password
        ):
            raise ImproperlyConfigured("Production DATABASE_URL must be a PostgreSQL connection URL.")
        query = parse_qs(parsed.query)
        if query.get("sslmode", [""])[0] not in {"require", "verify-ca", "verify-full"}:
            raise ImproperlyConfigured("Production PostgreSQL DATABASE_URL must require TLS.")
        return {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": unquote(parsed.path.lstrip("/")),
            "USER": unquote(parsed.username or ""),
            "PASSWORD": unquote(parsed.password or ""),
            "HOST": parsed.hostname,
            "PORT": parsed.port or 5432,
            "CONN_MAX_AGE": 60,
            "OPTIONS": {"sslmode": query["sslmode"][0]},
        }
    if database_url and database_url.startswith(("postgres://", "postgresql://")):
        parsed = urlparse(database_url)
        if not parsed.hostname or not parsed.path.strip("/"):
            raise ImproperlyConfigured("DATABASE_URL must contain a PostgreSQL host and database name.")
        query = parse_qs(parsed.query)
        return {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": unquote(parsed.path.lstrip("/")),
            "USER": unquote(parsed.username or ""),
            "PASSWORD": unquote(parsed.password or ""),
            "HOST": parsed.hostname or "",
            "PORT": parsed.port or 5432,
            "OPTIONS": {"sslmode": query["sslmode"][0]} if "sslmode" in query else {},
        }
    if database_url:
        if database_url == "sqlite:///:memory:" and APP_ENV == "test":
            return {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}
        if database_url.startswith("sqlite:///"):
            sqlite_path = database_url[len("sqlite:///"):]
            if not sqlite_path or sqlite_path == ":memory:":
                raise ImproperlyConfigured("Use a named SQLite file outside tests.")
            path = Path(sqlite_path)
            return {"ENGINE": "django.db.backends.sqlite3", "NAME": path if path.is_absolute() else BASE_DIR / path}
        raise ImproperlyConfigured("DATABASE_URL scheme is unsupported for this environment.")
    return {"ENGINE": "django.db.backends.sqlite3", "NAME": BASE_DIR / "db.sqlite3"}


DATABASES = {"default": _database_settings()}
if APP_ENV == "production":
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.db.DatabaseCache",
            "LOCATION": "airways_shared_cache",
            "TIMEOUT": 60 * 60,
        }
    }
else:
    CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}

AUTH_USER_MODEL = "accounts.User"
raw_admin_ip_allowlist = [
    address.strip()
    for address in os.environ.get("ADMIN_IP_ALLOWLIST", "").split(",")
    if address.strip()
]
try:
    ADMIN_IP_ALLOWLIST = tuple(
        ipaddress.ip_network(address, strict=False) for address in raw_admin_ip_allowlist
    )
except ValueError as exc:
    raise ImproperlyConfigured("ADMIN_IP_ALLOWLIST must contain valid IP addresses or CIDR networks.") from exc
if APP_ENV == "production" and not ADMIN_IP_ALLOWLIST:
    raise ImproperlyConfigured("ADMIN_IP_ALLOWLIST must be set in production.")

PII_ENCRYPTION_KEY = os.environ.get("PII_ENCRYPTION_KEY", "").strip()
PII_ENCRYPTION_PREVIOUS_KEYS = tuple(
    key.strip()
    for key in os.environ.get("PII_ENCRYPTION_PREVIOUS_KEYS", "").split(",")
    if key.strip()
)
if not PII_ENCRYPTION_KEY:
    if APP_ENV == "production":
        raise ImproperlyConfigured("PII_ENCRYPTION_KEY must be set in production.")
    PII_ENCRYPTION_KEY = base64.urlsafe_b64encode(
        hashlib.sha256(f"{SECRET_KEY}:airways-pii-encryption-v1".encode("utf-8")).digest()
    ).decode("ascii")
try:
    from cryptography.fernet import Fernet

    for encryption_key in (PII_ENCRYPTION_KEY, *PII_ENCRYPTION_PREVIOUS_KEYS):
        Fernet(encryption_key.encode("ascii"))
except (UnicodeEncodeError, ValueError) as exc:
    raise ImproperlyConfigured("PII encryption keys must be valid Fernet keys.") from exc

OTP_TOTP_ISSUER = "ZeroDay Airways"
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 12}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.Argon2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2SHA1PasswordHasher",
    "django.contrib.auth.hashers.BCryptSHA256PasswordHasher",
]
LOGIN_URL = "/accounts/login/"
LOGIN_REDIRECT_URL = "/"
LOGOUT_REDIRECT_URL = "/"

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS = [BASE_DIR / "static"]
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage",
    },
}
WHITENOISE_MANIFEST_STRICT = APP_ENV == "production"
MEDIA_ROOT = BASE_DIR / "private_media"
MEDIA_URL = "/private-media/"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_SECURE = APP_ENV == "production"
SESSION_COOKIE_AGE = 30 * 60
SESSION_SAVE_EVERY_REQUEST = True
CHECKOUT_TOKEN_TTL_SECONDS = 15 * 60
SESSION_COOKIE_NAME = "__Host-sessionid" if APP_ENV == "production" else "sessionid"
SESSION_COOKIE_PATH = "/"
SESSION_COOKIE_DOMAIN = None
CSRF_COOKIE_HTTPONLY = True
CSRF_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SECURE = APP_ENV == "production"
CSRF_COOKIE_NAME = "__Host-csrftoken" if APP_ENV == "production" else "csrftoken"
CSRF_COOKIE_PATH = "/"
CSRF_COOKIE_DOMAIN = None
CSRF_USE_SESSIONS = False
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"
SECURE_SSL_REDIRECT = APP_ENV == "production" and _env_bool("DJANGO_SSL_REDIRECT", True)
SECURE_HSTS_SECONDS = 31_536_000 if APP_ENV == "production" else 0
SECURE_HSTS_INCLUDE_SUBDOMAINS = APP_ENV == "production"
SECURE_HSTS_PRELOAD = APP_ENV == "production"
if APP_ENV == "production" and _env_bool("TRUST_PROXY_SSL_HEADER", False):
    # Only enable behind a trusted proxy that strips client-supplied forwarded headers.
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
CSRF_TRUSTED_ORIGINS = [
    origin.strip()
    for origin in os.environ.get("CSRF_TRUSTED_ORIGINS", "").split(",")
    if origin.strip()
]

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.SessionAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_PARSER_CLASSES": [
        "rest_framework.parsers.JSONParser",
        "rest_framework.parsers.FormParser",
        "rest_framework.parsers.MultiPartParser",
    ],
    "DEFAULT_THROTTLE_CLASSES": [
        "rest_framework.throttling.AnonRateThrottle",
        "rest_framework.throttling.UserRateThrottle",
    ],
    "DEFAULT_THROTTLE_RATES": {
        "anon": "120/hour",
        "user": "600/hour",
        "login": "5/minute",
        "registration": "3/hour",
        "booking_create": "10/hour",
        "checkout_session": "60/hour",
    },
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 20,
    "EXCEPTION_HANDLER": "core.api.safe_exception_handler",
}

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": "INFO"},
}
