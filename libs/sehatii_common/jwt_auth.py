"""JWT helpers shared by the resource services (directory, booking, notification).

Those services never see the private key: they verify the RS256 signature
locally with auth-service's public key (``keys/jwt_public.pem``), fetched at
start-up by the ``fetch_public_key`` command.
"""
from rest_framework.permissions import BasePermission

from .keys import fetch_public_key, load_public_key  # noqa: F401  (re-exported)


def simple_jwt_settings(base_dir):
    import sys

    key = load_public_key(base_dir)
    if "test" in sys.argv:
        from .testing import TEST_PUBLIC_KEY

        key = TEST_PUBLIC_KEY
    return {
        "ALGORITHM": "RS256",
        "SIGNING_KEY": None,
        "VERIFYING_KEY": key,
        "AUTH_HEADER_TYPES": ("Bearer",),
        "USER_ID_CLAIM": "user_id",
    }


def token_role(request):
    token = getattr(request, "auth", None)
    if token is None:
        return None
    try:
        return token.get("role")
    except AttributeError:
        return None


def account_id(request):
    """The auth-service account id carried by the token (``user_id`` claim)."""
    return int(request.user.id)


class _RolePermission(BasePermission):
    roles = ()
    message = "Votre rôle ne permet pas cette action."

    def has_permission(self, request, view):
        user = getattr(request, "user", None)
        return bool(user and user.is_authenticated and token_role(request) in self.roles)


def HasRole(*roles):
    """Build a permission class allowing only the given role claims."""
    return type(f"HasRole_{'_'.join(roles)}", (_RolePermission,), {"roles": tuple(roles)})


IsAdmin = HasRole("ADMIN")
IsDoctor = HasRole("DOCTOR")
IsPatient = HasRole("PATIENT")
