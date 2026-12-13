"""Free-slot computation, in Africa/Algiers local time."""
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from django.conf import settings
from django.utils import timezone

from .models import Appointment, Status


def local_tz():
    return ZoneInfo(settings.TIME_ZONE)


def _parse_time(value):
    return time.fromisoformat(value)


def day_bounds(day):
    tz = local_tz()
    start = datetime.combine(day, time.min, tzinfo=tz)
    return start, start + timedelta(days=1)


def all_slots(doctor, day):
    """Every slot start of the doctor's windows on that date (aware, local time)."""
    tz = local_tz()
    step = timedelta(minutes=int(doctor["slot_minutes"]))
    slots = []
    for window in doctor.get("availabilities", []):
        if int(window["weekday"]) != day.weekday():
            continue
        current = datetime.combine(day, _parse_time(window["start_time"]), tzinfo=tz)
        end = datetime.combine(day, _parse_time(window["end_time"]), tzinfo=tz)
        while current + step <= end:
            slots.append(current)
            current += step
    return sorted(slots)


def bookable_slots(doctor, day, now=None):
    """Slots on the doctor's grid that are not in the past (with a margin)."""
    now = now or timezone.now()
    limit = now + timedelta(minutes=settings.BOOKING_PAST_MARGIN_MINUTES)
    return [s for s in all_slots(doctor, day) if s > limit]


def free_slots(doctor, day, now=None):
    """Bookable slots minus those already BOOKED."""
    start, end = day_bounds(day)
    taken = set(
        Appointment.objects.filter(
            doctor_id=doctor["id"], status=Status.BOOKED, start_at__gte=start, start_at__lt=end
        ).values_list("start_at", flat=True)
    )
    return [s for s in bookable_slots(doctor, day, now) if s not in taken]
