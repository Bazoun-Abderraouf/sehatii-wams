from django.db import models


class Kind(models.TextChoices):
    APPOINTMENT_BOOKED = "APPOINTMENT_BOOKED", "Rendez-vous réservé"
    APPOINTMENT_CANCELLED = "APPOINTMENT_CANCELLED", "Rendez-vous annulé"


class Notification(models.Model):
    event_id = models.UUIDField()
    recipient_account_id = models.PositiveIntegerField(db_index=True)
    kind = models.CharField(max_length=30, choices=Kind.choices)
    title = models.CharField(max_length=120)
    body = models.TextField()
    appointment_id = models.PositiveIntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [
            # Idempotent consumer: a redelivered event creates nothing new.
            models.UniqueConstraint(fields=["event_id", "recipient_account_id"], name="one_notification_per_event_recipient")
        ]

    def __str__(self):
        return f"{self.title} -> {self.recipient_account_id}"
