import uuid

from django.db import models
from django.db.models import Q


class Status(models.TextChoices):
    BOOKED = "BOOKED", "Réservé"
    CANCELLED_BY_PATIENT = "CANCELLED_BY_PATIENT", "Annulé par le patient"
    CANCELLED_BY_DOCTOR = "CANCELLED_BY_DOCTOR", "Annulé par le médecin"
    CANCELLED_BY_ADMIN = "CANCELLED_BY_ADMIN", "Annulé par l'administration"


class Appointment(models.Model):
    patient_account_id = models.PositiveIntegerField(db_index=True)
    patient_name = models.CharField(max_length=150)
    # Snapshot of data owned by directory-service, copied at booking time.
    doctor_id = models.PositiveIntegerField(db_index=True)
    doctor_account_id = models.PositiveIntegerField(db_index=True)
    doctor_name = models.CharField(max_length=150)
    specialty_name = models.CharField(max_length=100)
    wilaya_name = models.CharField(max_length=60)
    start_at = models.DateTimeField()
    end_at = models.DateTimeField()
    status = models.CharField(max_length=24, choices=Status.choices, default=Status.BOOKED)
    cancel_reason = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["start_at", "id"]
        constraints = [
            # The double-booking guarantee lives in the database:
            # at most one BOOKED appointment per (doctor, start).
            models.UniqueConstraint(
                fields=["doctor_id", "start_at"],
                condition=Q(status="BOOKED"),
                name="one_booked_appointment_per_slot",
            )
        ]

    def __str__(self):
        return f"#{self.pk} {self.doctor_name} {self.start_at:%Y-%m-%d %H:%M} {self.status}"


class OutboxEvent(models.Model):
    """An event written in the same transaction as the appointment, published after commit."""

    event_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    routing_key = models.CharField(max_length=100)
    payload = models.JSONField()
    created_at = models.DateTimeField(auto_now_add=True)
    published_at = models.DateTimeField(null=True, blank=True, db_index=True)

    class Meta:
        ordering = ["created_at", "id"]

    def __str__(self):
        return f"{self.routing_key} {self.event_id} {'published' if self.published_at else 'pending'}"
