from django.conf import settings
from rest_framework import generics, mixins, permissions, status, viewsets
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenObtainPairView

from .models import Account
from .permissions import IsAdminRole
from .serializers import (
    AccountSerializer,
    AdminAccountSerializer,
    RegisterSerializer,
    SehatiiTokenObtainPairSerializer,
)


class RegisterView(generics.CreateAPIView):
    """POST /api/auth/register/ — a patient creates their own account."""

    serializer_class = RegisterSerializer
    permission_classes = [permissions.AllowAny]
    authentication_classes = []


class SehatiiTokenObtainPairView(TokenObtainPairView):
    """POST /api/auth/token/ — email + password -> access + refresh."""

    serializer_class = SehatiiTokenObtainPairSerializer


class MeView(generics.RetrieveAPIView):
    """GET /api/auth/me/ — the caller's own account."""

    serializer_class = AccountSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_object(self):
        return self.request.user


class PublicKeyView(APIView):
    """GET /api/auth/public-key/ — the RS256 public key the other services verify with."""

    permission_classes = [permissions.AllowAny]
    authentication_classes = []

    def get(self, request):
        return Response({"alg": "RS256", "public_key": settings.JWT_PUBLIC_KEY})


class AccountViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    """/api/auth/accounts/ — account management, ADMIN only.

    IsAdminRole checks the role; DjangoModelPermissions checks the ADMIN
    group's model permissions (add/change/delete account).
    """

    serializer_class = AdminAccountSerializer
    permission_classes = [IsAdminRole, permissions.DjangoModelPermissions]
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]

    def get_queryset(self):
        qs = Account.objects.all().order_by("id")
        role = self.request.query_params.get("role")
        if role:
            qs = qs.filter(role=role.upper())
        return qs

    def destroy(self, request, *args, **kwargs):
        return Response(
            {"detail": "La suppression est interdite : désactivez le compte (is_active=false)."},
            status=status.HTTP_405_METHOD_NOT_ALLOWED,
        )
