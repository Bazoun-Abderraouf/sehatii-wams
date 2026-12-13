from datetime import datetime

from django import template
from django.utils import timezone

register = template.Library()

STATUS_FR = {
    "BOOKED": "Réservé",
    "CANCELLED_BY_PATIENT": "Annulé par le patient",
    "CANCELLED_BY_DOCTOR": "Annulé par le médecin",
    "CANCELLED_BY_ADMIN": "Annulé par l'administration",
}


@register.filter
def isodate(value):
    """ISO 8601 string from an API -> aware datetime in local time."""
    if not value:
        return None
    try:
        return timezone.localtime(datetime.fromisoformat(value))
    except (TypeError, ValueError):
        return None


@register.filter
def status_fr(value):
    return STATUS_FR.get(value, value)
