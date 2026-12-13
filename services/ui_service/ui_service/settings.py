"""ui-service settings: the classic web application (Django templates, French)."""
from pathlib import Path
from urllib.parse import urlparse

from sehatii_common.conf import env, env_list, load_env, sqlite_database

BASE_DIR = Path(__file__).resolve().parent.parent
load_env(BASE_DIR / ".env")

from sehatii_common.settings_base import *  # noqa: E402,F401,F403
from sehatii_common.settings_base import CONSUL_URL  # noqa: E402

TRAEFIK_PREFIX = "/"
TRAEFIK_PRIORITY = 1  # the lowest: every /api/... route wins over the UI

INSTALLED_APPS = [
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "portal",
]

MIDDLEWARE = [
    "sehatii_common.instance.InstanceHeaderMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "portal.middleware.ApiErrorMiddleware",
]

ROOT_URLCONF = "ui_service.urls"
WSGI_APPLICATION = "ui_service.wsgi.application"
DATABASES = sqlite_database(BASE_DIR)

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.messages.context_processors.messages",
                "portal.context_processors.navigation",
            ],
        },
    },
]

# The JWTs live in the server-side Django session; the browser only holds the
# HttpOnly session cookie.
SESSION_ENGINE = "django.contrib.sessions.backends.db"
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_AGE = 60 * 60 * 24
MESSAGE_STORAGE = "django.contrib.messages.storage.session.SessionStorage"

# Every POST through Traefik needs the gateway's origin here (CSRF).
PUBLIC_ORIGINS = env_list("PUBLIC_ORIGINS", "http://localhost")
CSRF_TRUSTED_ORIGINS = PUBLIC_ORIGINS

STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATIC_ROOT.mkdir(exist_ok=True)
WHITENOISE_USE_FINDERS = True  # serve app static files without collectstatic

API_TIMEOUT_SECONDS = 5
# RabbitMQ address for the /systeme/ status page (TCP check only).
RABBITMQ_ADDR = env("RABBITMQ_ADDR", f"{urlparse(CONSUL_URL).hostname or 'localhost'}:5672")
