"""Transactional outbox: build events, publish the pending ones to RabbitMQ."""
import logging

from django.conf import settings
from django.utils import timezone

from sehatii_common.events import publish_many

from .models import OutboxEvent

log = logging.getLogger("sehatii.booking.outbox")


def event_payload(event_id, routing_key, appointment, cancelled_by=None):
    return {
        "event_id": str(event_id),
        "type": routing_key,
        "occurred_at": timezone.now().isoformat(),
        "appointment": {
            "id": appointment.id,
            "start_at": appointment.start_at.isoformat(),
            "end_at": appointment.end_at.isoformat(),
            "status": appointment.status,
            "cancel_reason": appointment.cancel_reason,
        },
        "patient": {"account_id": appointment.patient_account_id, "name": appointment.patient_name},
        "doctor": {
            "id": appointment.doctor_id,
            "account_id": appointment.doctor_account_id,
            "name": appointment.doctor_name,
            "specialty": appointment.specialty_name,
            "wilaya": appointment.wilaya_name,
        },
        "cancelled_by": cancelled_by,
    }


def add_event(routing_key, appointment, cancelled_by=None):
    """Write an outbox row. Call it inside the appointment's transaction."""
    event = OutboxEvent(routing_key=routing_key, payload={})
    event.payload = event_payload(event.event_id, routing_key, appointment, cancelled_by)
    event.save()
    return event


def publish_pending(limit=100):
    """Publish every pending event, oldest first. Returns how many were published.

    If RabbitMQ is down, the events simply stay pending: the booking already
    succeeded, and the next publish (or ``manage.py publish_outbox``) retries.
    """
    pending = list(OutboxEvent.objects.filter(published_at__isnull=True).order_by("created_at", "id")[:limit])
    if not pending:
        return 0
    try:
        confirmed = publish_many(settings.RABBITMQ_URL, [(e.event_id, e.routing_key, e.payload) for e in pending])
    except Exception as exc:
        log.warning("RabbitMQ unavailable, %d event(s) stay pending in the outbox: %s", len(pending), exc)
        return 0
    count = OutboxEvent.objects.filter(event_id__in=confirmed, published_at__isnull=True).update(
        published_at=timezone.now()
    )
    for e in pending:
        if str(e.event_id) in confirmed:
            log.info("published %s %s", e.routing_key, e.event_id)
    return count
