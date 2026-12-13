import json
import uuid
from unittest import mock

from rest_framework.test import APITestCase

from sehatii_common.testing import bearer

from .handlers import MalformedEvent, french_date_time, handle_event
from .management.commands.consume_events import process_message
from .models import Notification


def event(kind="appointment.booked", cancelled_by=None, reason="", event_id=None):
    return {
        "event_id": event_id or str(uuid.uuid4()),
        "type": kind,
        "occurred_at": "2026-12-12T10:00:00+00:00",
        "appointment": {"id": 1, "start_at": "2026-12-15T08:00:00+00:00", "end_at": "2026-12-15T08:30:00+00:00",
                        "status": "BOOKED", "cancel_reason": reason},
        "patient": {"account_id": 7, "name": "Yacine Haddad"},
        "doctor": {"id": 3, "account_id": 12, "name": "Amine Benali", "specialty": "Cardiologie", "wilaya": "Alger"},
        "cancelled_by": cancelled_by,
    }


class HandlerTests(APITestCase):
    def test_french_date_in_algiers_time(self):
        self.assertEqual(french_date_time("2026-12-15T08:00:00+00:00"), ("mardi 15 décembre 2026", "09:00"))

    def test_booked_creates_two(self):
        self.assertEqual(handle_event(event()), 2)
        patient = Notification.objects.get(recipient_account_id=7)
        doctor = Notification.objects.get(recipient_account_id=12)
        self.assertEqual(patient.body, "Rendez-vous confirmé avec Dr Amine Benali le mardi 15 décembre 2026 à 09:00.")
        self.assertEqual(doctor.body, "Nouveau rendez-vous : Yacine Haddad le mardi 15 décembre 2026 à 09:00.")
        self.assertEqual(patient.kind, "APPOINTMENT_BOOKED")

    def test_cancelled_by_doctor_has_reason_for_patient(self):
        handle_event(event("appointment.cancelled", cancelled_by="DOCTOR", reason="Urgence"))
        patient = Notification.objects.get(recipient_account_id=7)
        self.assertEqual(
            patient.body, "Rendez-vous du mardi 15 décembre 2026 à 09:00 annulé par le médecin. Motif : Urgence"
        )
        self.assertEqual(patient.kind, "APPOINTMENT_CANCELLED")

    def test_cancelled_by_patient(self):
        handle_event(event("appointment.cancelled", cancelled_by="PATIENT"))
        doctor = Notification.objects.get(recipient_account_id=12)
        self.assertIn("annulé par le patient", doctor.body)

    def test_idempotent(self):
        e = event()
        self.assertEqual(handle_event(e), 2)
        self.assertEqual(handle_event(e), 0)
        self.assertEqual(Notification.objects.count(), 2)

    def test_malformed(self):
        with self.assertRaises(MalformedEvent):
            handle_event({"event_id": "x", "type": "appointment.booked"})
        with self.assertRaises(MalformedEvent):
            handle_event({"nope": 1})


class WorkerCallbackTests(APITestCase):
    def call(self, body):
        channel = mock.Mock()
        method = mock.Mock(delivery_tag=5, routing_key="appointment.booked")
        result = process_message(channel, method, None, body)
        return result, channel

    def test_ack_after_handling(self):
        result, channel = self.call(json.dumps(event()).encode())
        self.assertEqual(result, "acked")
        channel.basic_ack.assert_called_once_with(delivery_tag=5)
        self.assertEqual(Notification.objects.count(), 2)

    def test_redelivery_acked_without_duplicates(self):
        body = json.dumps(event()).encode()
        self.call(body)
        result, channel = self.call(body)
        self.assertEqual(result, "acked")
        self.assertEqual(Notification.objects.count(), 2)

    def test_malformed_nacked_without_requeue(self):
        result, channel = self.call(b"{not json")
        self.assertEqual(result, "dropped")
        channel.basic_nack.assert_called_once_with(delivery_tag=5, requeue=False)

    @mock.patch("notifications.management.commands.consume_events.time.sleep")
    @mock.patch("notifications.management.commands.consume_events.handle_event")
    def test_database_error_requeued(self, handle, _sleep):
        from django.db import OperationalError

        handle.side_effect = OperationalError("database is locked")
        result, channel = self.call(json.dumps(event()).encode())
        self.assertEqual(result, "requeued")
        channel.basic_nack.assert_called_once_with(delivery_tag=5, requeue=True)


class ApiTests(APITestCase):
    def setUp(self):
        handle_event(event())
        handle_event(event("appointment.cancelled", cancelled_by="PATIENT"))
        self.patient = bearer(7, "PATIENT")
        self.other = bearer(99, "PATIENT")

    def test_list_own_only_newest_first(self):
        r = self.client.get("/api/notifications/notifications/", **self.patient)
        self.assertEqual(r.data["count"], 2)
        self.assertEqual(r.data["results"][0]["kind"], "APPOINTMENT_CANCELLED")
        self.assertEqual(self.client.get("/api/notifications/notifications/", **self.other).data["count"], 0)
        self.assertEqual(self.client.get("/api/notifications/notifications/").status_code, 401)

    def test_unread_count_and_mark_read(self):
        url = "/api/notifications/notifications/"
        self.assertEqual(self.client.get(url + "unread-count/", **self.patient).data["unread"], 2)
        nid = self.client.get(url, **self.patient).data["results"][0]["id"]
        self.assertEqual(self.client.post(f"{url}{nid}/read/", **self.other).status_code, 404)
        r = self.client.post(f"{url}{nid}/read/", **self.patient)
        self.assertTrue(r.data["is_read"])
        self.assertEqual(self.client.get(url + "unread-count/", **self.patient).data["unread"], 1)
        self.assertEqual(self.client.post(url + "read-all/", **self.patient).data["marked"], 1)
        self.assertEqual(self.client.get(url + "unread-count/", **self.patient).data["unread"], 0)
