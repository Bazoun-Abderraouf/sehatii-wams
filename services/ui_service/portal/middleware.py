from django.contrib import messages
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.http import urlencode

from .api_client import ApiUnavailable, SessionExpired


class ApiErrorMiddleware:
    """Turns API failures into friendly pages instead of a crash."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.get_response(request)

    def process_exception(self, request, exception):
        if isinstance(exception, SessionExpired):
            request.session.flush()
            messages.warning(request, "Session expirée, veuillez vous reconnecter.")
            return redirect(f"{reverse('login')}?{urlencode({'next': request.get_full_path()})}")
        if isinstance(exception, ApiUnavailable):
            return render(request, "portal/unavailable.html", status=503)
        return None
