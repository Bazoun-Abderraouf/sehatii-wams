"""Instance identity and the X-Sehatii-Instance response header."""
import os
import socket


def instance_name():
    name = os.environ.get("SERVICE_NAME", "service")
    host = os.environ.get("ADVERTISE_HOST") or socket.gethostname()
    port = os.environ.get("SERVICE_PORT", "")
    return f"{name}@{host}:{port}"


class InstanceHeaderMiddleware:
    """Adds ``X-Sehatii-Instance`` to every response.

    It makes Traefik's round-robin load balancing visible: two calls to the
    same URL can show two different instances.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        response["X-Sehatii-Instance"] = instance_name()
        return response
