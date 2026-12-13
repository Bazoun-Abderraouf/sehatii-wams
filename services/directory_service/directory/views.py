from django.shortcuts import get_object_or_404
from rest_framework import mixins, permissions, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound
from rest_framework.response import Response

from sehatii_common.jwt_auth import IsAdmin, IsDoctor, account_id, token_role

from .models import DoctorProfile, Specialty, WeeklyAvailability, Wilaya
from .serializers import (
    DoctorSelfSerializer,
    DoctorSerializer,
    SpecialtySerializer,
    WeeklyAvailabilitySerializer,
    WilayaSerializer,
)


class SpecialtyViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Specialty.objects.all()
    serializer_class = SpecialtySerializer
    permission_classes = [permissions.AllowAny]
    pagination_class = None


class WilayaViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Wilaya.objects.all()
    serializer_class = WilayaSerializer
    permission_classes = [permissions.AllowAny]
    pagination_class = None


class DoctorViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    """Search (public), profile management (ADMIN), own profile (DOCTOR)."""

    serializer_class = DoctorSerializer
    http_method_names = ["get", "post", "patch", "head", "options"]

    def get_permissions(self):
        if self.action in ("list", "retrieve"):
            return [permissions.AllowAny()]
        if self.action == "me":
            return [IsDoctor()]
        return [IsAdmin()]  # create, partial_update, by_account

    def get_queryset(self):
        qs = DoctorProfile.objects.select_related("specialty", "wilaya").prefetch_related("availabilities")
        params = self.request.query_params
        is_admin = token_role(self.request) == "ADMIN"
        # The public sees active doctors only; an admin sees all
        # (for the list, only when asking ?all=1, so search stays the same).
        show_all = is_admin and (self.action != "list" or params.get("all") == "1")
        if not show_all:
            qs = qs.filter(is_active=True)
        if self.action == "list":
            if params.get("specialty"):
                qs = qs.filter(specialty__code=params["specialty"])
            if params.get("wilaya"):
                qs = qs.filter(wilaya__code=params["wilaya"])
            if params.get("q"):
                qs = qs.filter(full_name__icontains=params["q"].strip())
        return qs

    def _own_profile(self):
        try:
            return DoctorProfile.objects.get(account_id=account_id(self.request))
        except DoctorProfile.DoesNotExist:
            raise NotFound("Aucun profil médecin pour ce compte.")

    @action(detail=False, methods=["get", "patch"], url_path="me")
    def me(self, request):
        profile = self._own_profile()
        if request.method == "PATCH":
            serializer = DoctorSelfSerializer(profile, data=request.data, partial=True)
            serializer.is_valid(raise_exception=True)
            serializer.save()
        return Response(DoctorSerializer(profile).data)

    @action(detail=False, methods=["get"], url_path=r"by-account/(?P<account_id>\d+)")
    def by_account(self, request, account_id=None):
        profile = get_object_or_404(DoctorProfile, account_id=int(account_id))
        return Response(DoctorSerializer(profile).data)


class AvailabilityViewSet(viewsets.ModelViewSet):
    """A doctor's own weekly windows."""

    serializer_class = WeeklyAvailabilitySerializer
    permission_classes = [IsDoctor]
    pagination_class = None

    def get_doctor(self):
        try:
            return DoctorProfile.objects.get(account_id=account_id(self.request))
        except DoctorProfile.DoesNotExist:
            raise NotFound("Aucun profil médecin pour ce compte.")

    def get_queryset(self):
        return WeeklyAvailability.objects.filter(doctor__account_id=account_id(self.request))

    def get_serializer_context(self):
        context = super().get_serializer_context()
        if self.action == "create":
            context["doctor"] = self.get_doctor()
        return context

    def perform_create(self, serializer):
        serializer.save(doctor=self.get_doctor())
