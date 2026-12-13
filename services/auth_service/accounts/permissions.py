from rest_framework.permissions import BasePermission


class IsAdminRole(BasePermission):
    """Allows the request only for an authenticated account whose role is ADMIN."""

    message = "Réservé à l'administrateur."

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and getattr(user, "role", None) == "ADMIN")
