"""The ``/health/`` endpoint that Consul's HTTP health check calls."""
import os

from django.db import connection
from django.http import JsonResponse

from .instance import instance_name


def health_view(request):
    status, code = "ok", 200
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
    except Exception:  # database unusable: Consul should mark us critical
        status, code = "db-error", 503
    return JsonResponse(
        {
            "status": status,
            "service": os.environ.get("SERVICE_NAME", "service"),
            "instance": instance_name(),
        },
        status=code,
    )
