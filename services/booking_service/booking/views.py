from datetime import date, timedelta

from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework import mixins, permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import APIException
from rest_framework.response import Response
from rest_framework.views import APIView

from sehatii_common.jwt_auth import IsPatient, account_id, token_role

from . import directory_client
from .models import Appointment, Status
from .outbox import add_event, publish_pending
from .serializers import AppointmentCreateSerializer, AppointmentSerializer, CancelSerializer
from .slots import bookable_slots, day_bounds, free_slots, local_tz


class DirectoryDown(APIException):
    status_code = 503
    default_detail = "Annuaire des médecins momentanément indisponible."
    default_code = "DIRECTORY_UNAVAILABLE"


def load_doctor(doctor_id):
    try:
        return directory_client.get_doctor(doctor_id)
    except directory_client.DirectoryUnavailable:
        raise DirectoryDown()


class DoctorSlotsView(APIView):
    """GET /api/booking/doctors/{doctor_id}/slots/?date=YYYY-MM-DD — public."""

    permission_classes = [permissions.AllowAny]
    authentication_classes = []

    def get(self, request, doctor_id):
        raw = request.query_params.get("date", "")
        try:
            day = date.fromisoformat(raw)
        except ValueError:
            return Response({"date": ["Date invalide (format AAAA-MM-JJ)."]}, status=400)
        today = timezone.localdate()
        if day > today + timedelta(days=settings.BOOKING_MAX_DAYS_AHEAD):
            return Response({"date": [f"Au plus {settings.BOOKING_MAX_DAYS_AHEAD} jours à l'avance."]}, status=400)
        doctor = load_doctor(doctor_id)
        if doctor is None or not doctor.get("is_active", True):
            return Response({"detail": "Médecin introuvable."}, status=404)
        slots = free_slots(doctor, day) if day >= today else []
        return Response(
            {
                "doctor_id": doctor["id"],
                "date": day.isoformat(),
                "slot_minutes": doctor["slot_minutes"],
                "slots": [s.isoformat() for s in slots],
            }
        )


class AppointmentViewSet(
    mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.CreateModelMixin, viewsets.GenericViewSet
):
    """Appointments: a patient books; each role sees only its own (admin: all)."""

    serializer_class = AppointmentSerializer

    def get_permissions(self):
        if self.action == "create":
            return [IsPatient()]
        return [permissions.IsAuthenticated()]

    def get_queryset(self):
        role = token_role(self.request)
        me = account_id(self.request)
        qs = Appointment.objects.all()
        if role == "PATIENT":
            qs = qs.filter(patient_account_id=me)
        elif role == "DOCTOR":
            qs = qs.filter(doctor_account_id=me)
        elif role != "ADMIN":
            qs = qs.none()
        params = self.request.query_params
        if params.get("status"):
            qs = qs.filter(status=params["status"].upper())
        if params.get("date"):
            try:
                start, end = day_bounds(date.fromisoformat(params["date"]))
                qs = qs.filter(start_at__gte=start, start_at__lt=end)
            except ValueError:
                qs = qs.none()
        if params.get("doctor_id"):
            qs = qs.filter(doctor_id=params["doctor_id"])
        return qs.order_by("start_at", "id")

    def create(self, request, *args, **kwargs):
        data = AppointmentCreateSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        doctor_id = data.validated_data["doctor_id"]
        start_at = data.validated_data["start_at"]

        doctor = load_doctor(doctor_id)
        if doctor is None or not doctor.get("is_active", True):
            return Response({"doctor_id": ["Médecin introuvable."]}, status=400)
        local_start = start_at.astimezone(local_tz())
        # 400 if the time is not on the doctor's grid (or is past). A slot that
        # is already taken is left to the database: the partial unique
        # constraint rejects it, and we answer 409.
        if local_start not in bookable_slots(doctor, local_start.date()):
            return Response({"start_at": ["Créneau indisponible."]}, status=400)

        try:
            with transaction.atomic():
                appointment = Appointment.objects.create(
                    patient_account_id=account_id(request),
                    patient_name=request.auth.get("full_name", ""),
                    doctor_id=doctor["id"],
                    doctor_account_id=doctor["account_id"],
                    doctor_name=doctor["full_name"],
                    specialty_name=doctor.get("specialty_name", ""),
                    wilaya_name=doctor.get("wilaya_name", ""),
                    start_at=local_start,
                    end_at=local_start + timedelta(minutes=int(doctor["slot_minutes"])),
                )
                add_event("appointment.booked", appointment)
                transaction.on_commit(publish_pending)
        except IntegrityError:
            return Response(
                {"code": "SLOT_TAKEN", "detail": "Ce créneau vient d'être réservé."}, status=status.HTTP_409_CONFLICT
            )
        return Response(AppointmentSerializer(appointment).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        appointment = self.get_object()  # outside get_queryset -> 404
        role = token_role(request)
        serializer = CancelSerializer(data=request.data, context={"role": role})
        serializer.is_valid(raise_exception=True)
        if appointment.status != Status.BOOKED:
            return Response(
                {"code": "NOT_CANCELLABLE", "detail": "Ce rendez-vous n'est plus annulable."},
                status=status.HTTP_409_CONFLICT,
            )
        if role == "PATIENT" and appointment.start_at <= timezone.now():
            return Response(
                {"code": "NOT_CANCELLABLE", "detail": "Un rendez-vous passé ne peut pas être annulé."},
                status=status.HTTP_409_CONFLICT,
            )
        new_status = {
            "PATIENT": Status.CANCELLED_BY_PATIENT,
            "DOCTOR": Status.CANCELLED_BY_DOCTOR,
            "ADMIN": Status.CANCELLED_BY_ADMIN,
        }[role]
        with transaction.atomic():
            appointment.status = new_status
            appointment.cancel_reason = serializer.validated_data["reason"]
            appointment.cancelled_at = timezone.now()
            appointment.save(update_fields=["status", "cancel_reason", "cancelled_at"])
            add_event("appointment.cancelled", appointment, cancelled_by=role)
            transaction.on_commit(publish_pending)
        return Response(AppointmentSerializer(appointment).data)
