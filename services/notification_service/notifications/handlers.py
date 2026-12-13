"""Turn an appointment event into notifications (pure function, unit-tested)."""
from datetime import datetime
from zoneinfo import ZoneInfo

from django.conf import settings

from .models import Kind, Notification

DAYS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
MONTHS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre",
          "novembre", "décembre"]
BY = {"PATIENT": "le patient", "DOCTOR": "le médecin", "ADMIN": "l'administration"}


class MalformedEvent(ValueError):
    pass


def french_date_time(iso_value):
    """'2026-12-15T08:00:00+00:00' -> ('mardi 15 décembre 2026', '09:00') in Algiers time."""
    dt = datetime.fromisoformat(iso_value).astimezone(ZoneInfo(settings.TIME_ZONE))
    return f"{DAYS[dt.weekday()]} {dt.day} {MONTHS[dt.month - 1]} {dt.year}", dt.strftime("%H:%M")


def build_messages(payload):
    """Return ``[(recipient_account_id, kind, title, body), ...]`` for an event."""
    try:
        event_type = payload["type"]
        appointment = payload["appointment"]
        patient = payload["patient"]
        doctor = payload["doctor"]
        day, hour = french_date_time(appointment["start_at"])
    except (KeyError, TypeError, ValueError) as exc:
        raise MalformedEvent(str(exc)) from exc

    if event_type == "appointment.booked":
        return [
            (int(patient["account_id"]), Kind.APPOINTMENT_BOOKED, "Rendez-vous confirmé",
             f"Rendez-vous confirmé avec Dr {doctor['name']} le {day} à {hour}."),
            (int(doctor["account_id"]), Kind.APPOINTMENT_BOOKED, "Nouveau rendez-vous",
             f"Nouveau rendez-vous : {patient['name']} le {day} à {hour}."),
        ]
    if event_type == "appointment.cancelled":
        by = payload.get("cancelled_by") or "PATIENT"
        base = f"Rendez-vous du {day} à {hour} annulé par {BY.get(by, 'le patient')}."
        reason = (appointment.get("cancel_reason") or "").strip()
        patient_body = f"{base} Motif : {reason}" if reason and by in ("DOCTOR", "ADMIN") else base
        doctor_body = f"{base} Patient : {patient['name']}."
        return [
            (int(patient["account_id"]), Kind.APPOINTMENT_CANCELLED, "Rendez-vous annulé", patient_body),
            (int(doctor["account_id"]), Kind.APPOINTMENT_CANCELLED, "Rendez-vous annulé", doctor_body),
        ]
    raise MalformedEvent(f"unknown event type {event_type!r}")


def handle_event(payload):
    """Create the notifications of one event. Idempotent. Returns how many were new."""
    if not isinstance(payload, dict) or "event_id" not in payload:
        raise MalformedEvent("missing event_id")
    created = 0
    for recipient, kind, title, body in build_messages(payload):
        _, was_created = Notification.objects.get_or_create(
            event_id=payload["event_id"],
            recipient_account_id=recipient,
            defaults={
                "kind": kind,
                "title": title,
                "body": body,
                "appointment_id": payload["appointment"].get("id"),
            },
        )
        created += int(was_created)
    return created
