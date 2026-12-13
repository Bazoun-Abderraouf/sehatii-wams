from django.urls import include, path

from sehatii_common.health import health_view

urlpatterns = [
    path("health/", health_view),
    path("api/notifications/", include("notifications.urls")),
]
