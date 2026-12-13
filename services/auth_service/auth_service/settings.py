"""auth-service settings: accounts, roles, and RS256 JWT issuing."""
import logging
import sys
from datetime import timedelta
from pathlib import Path

from sehatii_common.conf import env, load_env, sqlite_database

BASE_DIR = Path(__file__).resolve().parent.parent
load_env(BASE_DIR / ".env")

from sehatii_common.settings_base import *  # noqa: E402,F401,F403
from sehatii_common.settings_base import REST_FRAMEWORK_BASE  # noqa: E402

TRAEFIK_PREFIX = "/api/auth"

INSTALLED_APPS = [
    "django.contrib.contenttypes",
    "django.contrib.auth",
    "rest_framework",
    "accounts",
]

MIDDLEWARE = [
    "sehatii_common.instance.InstanceHeaderMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.common.CommonMiddleware",
]

ROOT_URLCONF = "auth_service.urls"
WSGI_APPLICATION = "auth_service.wsgi.application"
DATABASES = sqlite_database(BASE_DIR)

# Custom user model, set before the first migration.
AUTH_USER_MODEL = "accounts.Account"
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 8}},
]

FIRST_ADMIN_EMAIL = env("FIRST_ADMIN_EMAIL", "")
FIRST_ADMIN_PASSWORD = env("FIRST_ADMIN_PASSWORD", "")

REST_FRAMEWORK = {
    **REST_FRAMEWORK_BASE,
    "DEFAULT_AUTHENTICATION_CLASSES": ["rest_framework_simplejwt.authentication.JWTAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
}

# --- RS256 key pair -------------------------------------------------------
# Generated on the auth laptop by scripts/gen_jwt_keys.py; never committed.
KEYS_DIR = Path(env("KEYS_DIR", str(BASE_DIR / "keys")))
PRIVATE_KEY_PATH = KEYS_DIR / "jwt_private.pem"
PUBLIC_KEY_PATH = KEYS_DIR / "jwt_public.pem"


def _read_keys():
    if PRIVATE_KEY_PATH.exists() and PUBLIC_KEY_PATH.exists():
        return PRIVATE_KEY_PATH.read_text(), PUBLIC_KEY_PATH.read_text()
    # No key files yet (tests, or a command run before gen_jwt_keys.py):
    # use a throw-away in-memory pair so Django can start.
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import rsa

    if "test" not in sys.argv:
        logging.getLogger("sehatii.auth").warning("JWT keys missing in %s: using a temporary key pair", KEYS_DIR)
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    private = key.private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
    ).decode()
    public = key.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
    ).decode()
    return private, public


JWT_PRIVATE_KEY, JWT_PUBLIC_KEY = _read_keys()

SIMPLE_JWT = {
    "ALGORITHM": "RS256",
    "SIGNING_KEY": JWT_PRIVATE_KEY,
    "VERIFYING_KEY": JWT_PUBLIC_KEY,
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=30),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=1),
    "ROTATE_REFRESH_TOKENS": False,
    "AUTH_HEADER_TYPES": ("Bearer",),
    "USER_ID_FIELD": "id",
    "USER_ID_CLAIM": "user_id",
    "UPDATE_LAST_LOGIN": False,
}
