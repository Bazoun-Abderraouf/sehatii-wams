"""Settings shared by all five Django projects.

Each project's ``settings.py`` does ``from sehatii_common.settings_base import *``
after loading its ``.env``, then adds its own apps and options. Keeping the
common part here avoids five diverging copies.
"""
import os
import sys
from urllib.parse import quote

from .conf import env, env_bool

SECRET_KEY = env("DJANGO_SECRET_KEY", "dev-insecure-change-me")
DEBUG = env_bool("DJANGO_DEBUG", False)
# Services are only reached through Traefik and Consul on a private network;
# a production deployment would restrict ALLOWED_HOSTS.
ALLOWED_HOSTS = ["*"]

SERVICE_NAME = env("SERVICE_NAME", "service")
SERVICE_PORT = int(env("SERVICE_PORT", "8000"))
ADVERTISE_HOST = env("ADVERTISE_HOST", "127.0.0.1")
CONSUL_URL = env("CONSUL_URL", "http://localhost:8500")
GATEWAY_URL = env("GATEWAY_URL", "http://localhost").rstrip("/")
# Either a full RABBITMQ_URL (Docker Compose), or host + password (run.sh /
# run.ps1 on the laptops). Never the "guest" user: it only works on localhost.
RABBITMQ_URL = env("RABBITMQ_URL") or "amqp://{}:{}@{}:5672/%2F".format(
    quote(env("RABBITMQ_USER", "sehatii"), safe=""),
    quote(env("RABBITMQ_PASSWORD", ""), safe=""),
    env("RABBITMQ_HOST", "localhost"),
)

LANGUAGE_CODE = "fr-fr"
TIME_ZONE = env("TZ_NAME", "Africa/Algiers")
USE_I18N = True
USE_TZ = True
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"plain": {"format": "%(asctime)s %(levelname)s %(name)s: %(message)s"}},
    "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "plain"}},
    "root": {"handlers": ["console"], "level": "CRITICAL" if "test" in sys.argv else os.environ.get("LOG_LEVEL", "INFO")},
    "loggers": {
        "django.db.backends": {"level": "WARNING"},
        "pika": {"level": "WARNING"},
        # Keep test output readable: expected 4xx answers are not news there.
        "django.request": {"level": "ERROR" if "test" in sys.argv else "WARNING"},
    },
}

REST_FRAMEWORK_BASE = {
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 10,
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_PARSER_CLASSES": ["rest_framework.parsers.JSONParser"],
}
