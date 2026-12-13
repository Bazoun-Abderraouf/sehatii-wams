"""booking-service settings: appointments, slots, outbox."""
from pathlib import Path

from sehatii_common.conf import load_env, sqlite_database

BASE_DIR = Path(__file__).resolve().parent.parent
load_env(BASE_DIR / ".env")

from sehatii_common.jwt_auth import simple_jwt_settings  # noqa: E402
from sehatii_common.settings_base import *  # noqa: E402,F401,F403
from sehatii_common.settings_base import REST_FRAMEWORK_BASE  # noqa: E402

TRAEFIK_PREFIX = "/api/booking"

INSTALLED_APPS = [
    "django.contrib.contenttypes",
    "django.contrib.auth",  # required by DRF / Simple JWT imports; no users stored here
    "rest_framework",
    "booking",
]

MIDDLEWARE = [
    "sehatii_common.instance.InstanceHeaderMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.common.CommonMiddleware",
]

ROOT_URLCONF = "booking_service.urls"
WSGI_APPLICATION = "booking_service.wsgi.application"
DATABASES = sqlite_database(BASE_DIR)

REST_FRAMEWORK = {
    **REST_FRAMEWORK_BASE,
    # Stateless: the token is verified locally with auth-service's public key,
    # no user table here (request.user is a TokenUser).
    "DEFAULT_AUTHENTICATION_CLASSES": ["rest_framework_simplejwt.authentication.JWTStatelessUserAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
}
SIMPLE_JWT = simple_jwt_settings(BASE_DIR)

# How far ahead a patient can look for slots, and the margin before "now".
BOOKING_MAX_DAYS_AHEAD = 60
BOOKING_PAST_MARGIN_MINUTES = 15
DIRECTORY_TIMEOUT_SECONDS = 3
