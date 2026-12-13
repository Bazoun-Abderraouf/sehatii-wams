from functools import wraps

from django.contrib import messages
from django.shortcuts import redirect
from django.urls import reverse
from django.utils.http import urlencode


def login_required_session(view):
    """Like @login_required, for our token-in-session login."""

    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not request.session.get("access"):
            return redirect(f"{reverse('login')}?{urlencode({'next': request.get_full_path()})}")
        return view(request, *args, **kwargs)

    return wrapper


def role_required(*roles):
    """Protect a page: logged in, and with one of these roles."""

    def decorator(view):
        @wraps(view)
        @login_required_session
        def wrapper(request, *args, **kwargs):
            if request.session.get("role") not in roles:
                messages.error(request, "Cette page n'est pas accessible avec votre compte.")
                return redirect("home")
            return view(request, *args, **kwargs)

        return wrapper

    return decorator
