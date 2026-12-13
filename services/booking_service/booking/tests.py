from datetime import date, datetime, timedelta
from unittest import mock
from zoneinfo import ZoneInfo

from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APITestCase

from sehatii_common.testing import bearer

from . import directory_client
from .models import Appointment, OutboxEvent, Status
from .slots import all_slots, free_slots

ALGIERS = ZoneInfo("Africa/Algiers")


def next_weekday(weekday, min_days=2):
    day = timezone.localdate() + timedelta(days=min_days)
    while day.weekday() != weekday:
        day += timedelta(days=1)
    return day


def doctor_data(doctor_id=3, account_id=12, slot_minutes=30, active=True):
    return {
        "id": doctor_id,
        "account_id": account_id,
        "full_name": "Amine Benali",
        "specialty_name": "Cardiologie",
        "wilaya_name": "Alger",
        "slot_minutes": slot_minutes,
        "is_active": active,
        "availabilities": [
            {"weekday": 6, "start_time": "09:00:00", "end_time": "10:30:00"},
            {"weekday": 6, "start_time": "13:30:00", "end_time": "14:30:00"},
            {"weekday": 0, "start_time": "08:00:00", "end_time": "09:00:00"},
        ],
    }


class SlotComputationTests(APITestCase):
    def test_windows_cut_into_slots_in_algiers_time(self):
        sunday = next_weekday(6)
        slots = all_slots(doctor_data(), sunday)
        self.assertEqual([s.strftime("%H:%M") for s in slots], ["09:00", "09:30", "10:00", "13:30", "14:00"])
        self.assertEqual(slots[0].utcoffset(), timedelta(hours=1))  # Algiers is UTC+1

    def test_other_slot_length(self):
        slots = all_slots(doctor_data(slot_minutes=20), next_weekday(0))
        self.assertEqual([s.strftime("%H:%M") for s in slots], ["08:00", "08:20", "08:40"])

    def test_past_slots_removed_with_margin(self):
        sunday = next_weekday(6)
        now = datetime.combine(sunday, datetime.min.time(), tzinfo=ALGIERS).replace(hour=9, minute=20)
        slots = free_slots(doctor_data(), sunday, now=now)
        # 09:00 and 09:30 are gone (09:30 is within the 15-minute margin).
        self.assertEqual([s.strftime("%H:%M") for s in slots], ["10:00", "13:30", "14:00"])

    def test_booked_slots_removed(self):
        sunday = next_weekday(6)
        start = datetime.combine(sunday, datetime.min.time(), tzinfo=ALGIERS).replace(hour=9, minute=30)
        Appointment.objects.create(
            patient_account_id=7, patient_name="P", doctor_id=3, doctor_account_id=12, doctor_name="D",
            specialty_name="C", wilaya_name="A", start_at=start, end_at=start + timedelta(minutes=30),
        )
        cancelled = start + timedelta(minutes=30)
        Appointment.objects.create(
            patient_account_id=7, patient_name="P", doctor_id=3, doctor_account_id=12, doctor_name="D",
            specialty_name="C", wilaya_name="A", start_at=cancelled, end_at=cancelled + timedelta(minutes=30),
            status=Status.CANCELLED_BY_PATIENT,
        )
        slots = [s.strftime("%H:%M") for s in free_slots(doctor_data(), sunday)]
        self.assertNotIn("09:30", slots)
        self.assertIn("10:00", slots)  # a cancelled slot is free again


@mock.patch("booking.outbox.publish_many", side_effect=lambda url, events: [str(e[0]) for e in events])
@mock.patch("booking.directory_client.get_doctor", side_effect=lambda doctor_id: doctor_data() if doctor_id == 3 else None)
class BookingApiTests(APITestCase):
    def setUp(self):
        self.sunday = next_weekday(6)
        self.slot = datetime.combine(self.sunday, datetime.min.time(), tzinfo=ALGIERS).replace(hour=9)
        self.patient = bearer(7, "PATIENT", full_name="Yacine Patient")
        self.patient2 = bearer(8, "PATIENT", full_name="Other Patient")
        self.doctor = bearer(12, "DOCTOR")
        self.other_doctor = bearer(13, "DOCTOR")
        self.admin = bearer(1, "ADMIN")

    def book(self, who, start=None, doctor_id=3):
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.post(
                "/api/booking/appointments/",
                {"doctor_id": doctor_id, "start_at": (start or self.slot).isoformat()},
                format="json", **who,
            )

    def cancel(self, who, appointment_id, reason=""):
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.post(
                f"/api/booking/appointments/{appointment_id}/cancel/", {"reason": reason}, format="json", **who
            )

    def test_slots_endpoint(self, *_):
        r = self.client.get(f"/api/booking/doctors/3/slots/?date={self.sunday}")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["slot_minutes"], 30)
        self.assertEqual(r.data["slots"][0], self.slot.isoformat())
        self.assertEqual(self.client.get("/api/booking/doctors/99/slots/?date=" + str(self.sunday)).status_code, 404)
        self.assertEqual(self.client.get("/api/booking/doctors/3/slots/?date=bad").status_code, 400)
        far = timezone.localdate() + timedelta(days=61)
        self.assertEqual(self.client.get(f"/api/booking/doctors/3/slots/?date={far}").status_code, 400)

    def test_book_happy_path(self, _get, publish):
        r = self.book(self.patient)
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(r.data["patient_name"], "Yacine Patient")
        self.assertEqual(r.data["doctor_account_id"], 12)
        event = OutboxEvent.objects.get()
        self.assertEqual(event.routing_key, "appointment.booked")
        self.assertEqual(event.payload["appointment"]["id"], r.data["id"])
        self.assertEqual(event.payload["patient"]["account_id"], 7)
        self.assertIsNone(event.payload["cancelled_by"])
        self.assertIsNotNone(event.published_at)  # published after commit
        publish.assert_called_once()

    def test_only_patients_book(self, *_):
        self.assertEqual(self.book(self.doctor).status_code, 403)
        r = self.client.post("/api/booking/appointments/", {"doctor_id": 3, "start_at": self.slot.isoformat()}, format="json")
        self.assertEqual(r.status_code, 401)

    def test_slot_not_on_grid_or_past_400(self, *_):
        past = datetime.combine(timezone.localdate() - timedelta(days=7), datetime.min.time(), tzinfo=ALGIERS)
        self.assertEqual(self.book(self.patient, start=past.replace(hour=9)).status_code, 400)
        r = self.book(self.patient, start=self.slot + timedelta(minutes=10))
        self.assertEqual(r.status_code, 400)
        self.assertIn("start_at", r.data)
        self.assertEqual(self.book(self.patient, doctor_id=99).status_code, 400)

    def test_double_booking_409_through_constraint(self, *_):
        self.assertEqual(self.book(self.patient).status_code, 201)
        # The second booking of the same slot is refused by the database constraint.
        r = self.book(self.patient2)
        self.assertEqual(r.status_code, 409)
        self.assertEqual(r.data["code"], "SLOT_TAKEN")
        self.assertEqual(Appointment.objects.count(), 1)
        self.assertEqual(OutboxEvent.objects.count(), 1)  # the failed transaction wrote nothing

    def test_querysets_per_role(self, *_):
        appointment_id = self.book(self.patient).data["id"]
        self.assertEqual(self.client.get("/api/booking/appointments/", **self.patient).data["count"], 1)
        self.assertEqual(self.client.get("/api/booking/appointments/", **self.patient2).data["count"], 0)
        self.assertEqual(self.client.get("/api/booking/appointments/", **self.doctor).data["count"], 1)
        self.assertEqual(self.client.get("/api/booking/appointments/", **self.other_doctor).data["count"], 0)
        self.assertEqual(self.client.get("/api/booking/appointments/", **self.admin).data["count"], 1)
        self.assertEqual(self.client.get(f"/api/booking/appointments/{appointment_id}/", **self.patient2).status_code, 404)
        self.assertEqual(self.client.get(f"/api/booking/appointments/{appointment_id}/", **self.patient).status_code, 200)
        self.assertEqual(self.client.get("/api/booking/appointments/").status_code, 401)

    def test_filters(self, *_):
        self.book(self.patient)
        r = self.client.get(f"/api/booking/appointments/?date={self.sunday}", **self.doctor)
        self.assertEqual(r.data["count"], 1)
        r = self.client.get(f"/api/booking/appointments/?date={self.sunday + timedelta(days=1)}", **self.doctor)
        self.assertEqual(r.data["count"], 0)
        r = self.client.get("/api/booking/appointments/?status=CANCELLED_BY_PATIENT", **self.doctor)
        self.assertEqual(r.data["count"], 0)

    def test_patient_cancels(self, *_):
        appointment_id = self.book(self.patient).data["id"]
        r = self.cancel(self.patient, appointment_id)
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(r.data["status"], "CANCELLED_BY_PATIENT")
        event = OutboxEvent.objects.get(routing_key="appointment.cancelled")
        self.assertEqual(event.payload["cancelled_by"], "PATIENT")
        r = self.cancel(self.patient, appointment_id)
        self.assertEqual(r.status_code, 409)
        self.assertEqual(r.data["code"], "NOT_CANCELLABLE")
        # The slot is free again.
        self.assertEqual(self.book(self.patient2).status_code, 201)

    def test_doctor_needs_reason(self, *_):
        appointment_id = self.book(self.patient).data["id"]
        self.assertEqual(self.cancel(self.doctor, appointment_id).status_code, 400)
        r = self.cancel(self.doctor, appointment_id, reason="Urgence")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["status"], "CANCELLED_BY_DOCTOR")
        self.assertEqual(r.data["cancel_reason"], "Urgence")

    def test_admin_cancel_and_strangers_404(self, *_):
        appointment_id = self.book(self.patient).data["id"]
        self.assertEqual(self.cancel(self.patient2, appointment_id).status_code, 404)
        self.assertEqual(self.cancel(self.other_doctor, appointment_id, "x").status_code, 404)
        self.assertEqual(self.cancel(self.admin, appointment_id).status_code, 400)
        self.assertEqual(self.cancel(self.admin, appointment_id, "Fermeture").data["status"], "CANCELLED_BY_ADMIN")

    def test_patient_cannot_cancel_past(self, *_):
        past = timezone.now() - timedelta(days=1)
        a = Appointment.objects.create(
            patient_account_id=7, patient_name="P", doctor_id=3, doctor_account_id=12, doctor_name="D",
            specialty_name="C", wilaya_name="A", start_at=past, end_at=past + timedelta(minutes=30),
        )
        self.assertEqual(self.cancel(self.patient, a.id).status_code, 409)

    def test_outbox_stays_pending_when_rabbitmq_down(self, _get, publish):
        publish.side_effect = ConnectionError("broker down")
        r = self.book(self.patient)
        self.assertEqual(r.status_code, 201)  # the booking still succeeds
        event = OutboxEvent.objects.get()
        self.assertIsNone(event.published_at)
        publish.side_effect = lambda url, events: [str(e[0]) for e in events]
        from .outbox import publish_pending

        self.assertEqual(publish_pending(), 1)
        event.refresh_from_db()
        self.assertIsNotNone(event.published_at)


class DirectoryDiscoveryTests(APITestCase):
    def setUp(self):
        from sehatii_common import consul

        consul.clear_cache()

    @override_settings(GATEWAY_URL="http://gateway.test")
    def test_uses_consul_then_falls_back_to_gateway(self):
        ok = mock.Mock(status_code=200)
        ok.json.return_value = doctor_data()
        with mock.patch("sehatii_common.consul.pick", return_value=("10.0.0.5", 8002)), \
                mock.patch("booking.directory_client.requests.get", return_value=ok) as get:
            directory_client.get_doctor(3)
        self.assertEqual(get.call_args[0][0], "http://10.0.0.5:8002/api/directory/doctors/3/")

        with mock.patch("sehatii_common.consul.pick", side_effect=LookupError("no instance")), \
                mock.patch("booking.directory_client.requests.get", return_value=ok) as get:
            self.assertEqual(directory_client.get_doctor(3)["id"], 3)
        self.assertEqual(get.call_args[0][0], "http://gateway.test/api/directory/doctors/3/")

    def test_both_paths_down_503(self):
        import requests

        with mock.patch("sehatii_common.consul.pick", side_effect=LookupError("x")), \
                mock.patch("booking.directory_client.requests.get", side_effect=requests.ConnectionError("down")):
            r = self.client.get(f"/api/booking/doctors/3/slots/?date={date.today()}")
        self.assertEqual(r.status_code, 503)
