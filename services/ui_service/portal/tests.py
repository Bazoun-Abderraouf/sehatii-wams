import base64
import json
from unittest import mock

import requests
from django.test import TestCase, override_settings

GATEWAY = "http://gw.test"


def fake_jwt(role="PATIENT", user_id=7, name="Yacine Haddad"):
    def part(d):
        return base64.urlsafe_b64encode(json.dumps(d).encode()).rstrip(b"=").decode()
    return f"{part({'alg': 'RS256'})}.{part({'user_id': str(user_id), 'role': role, 'full_name': name, 'email': 'y@t.dz'})}.sig"


class FakeResponse:
    def __init__(self, status=200, body=None):
        self.status_code = status
        self._body = body if body is not None else {}

    def json(self):
        if isinstance(self._body, Exception):
            raise self._body
        return self._body


DOCTOR = {"id": 3, "account_id": 12, "full_name": "Amine Benali", "specialty_name": "Cardiologie",
          "wilaya_name": "Alger", "address": "", "phone": "", "bio": "", "consultation_fee_dzd": "2000.00",
          "slot_minutes": 30, "is_active": True, "availabilities": []}


class FakeGateway:
    """Routes (method, path) to canned responses and records every call."""

    def __init__(self, routes=None):
        self.routes = {
            ("GET", "/api/directory/specialties/"): FakeResponse(200, [{"code": "cardiologie", "name_fr": "Cardiologie"}]),
            ("GET", "/api/directory/wilayas/"): FakeResponse(200, [{"code": 16, "name": "Alger"}]),
            ("GET", "/api/notifications/notifications/unread-count/"): FakeResponse(200, {"unread": 2}),
            ("GET", "/api/directory/doctors/"): FakeResponse(200, {"count": 1, "next": None, "previous": None, "results": [DOCTOR]}),
            ("GET", "/api/directory/doctors/3/"): FakeResponse(200, DOCTOR),
            ("GET", "/api/booking/doctors/3/slots/"): FakeResponse(200, {"slots": ["2030-01-06T09:00:00+01:00"]}),
            ("GET", "/api/booking/appointments/"): FakeResponse(200, {"count": 0, "next": None, "results": []}),
        }
        self.routes.update(routes or {})
        self.calls = []

    def __call__(self, method, url, json=None, params=None, headers=None, timeout=None):
        path = url.replace(GATEWAY, "")
        self.calls.append((method, path, json, headers or {}))
        response = self.routes.get((method, path))
        if callable(response):
            return response(json=json, headers=headers or {})
        if isinstance(response, Exception):
            raise response
        return response or FakeResponse(404, {"detail": "not found"})

    def called(self, method, path):
        return [c for c in self.calls if c[0] == method and c[1] == path]


@override_settings(GATEWAY_URL=GATEWAY)
class UiTestBase(TestCase):
    def gateway(self, routes=None):
        gw = FakeGateway(routes)
        patcher = mock.patch("portal.api_client.requests.request", side_effect=gw)
        patcher.start()
        self.addCleanup(patcher.stop)
        return gw

    def login_as(self, role="PATIENT", user_id=7):
        session = self.client.session
        session["access"] = fake_jwt(role, user_id)
        session["refresh"] = "refresh-token"
        session["role"] = role
        session["user_id"] = user_id
        session["full_name"] = "Test"
        session.save()


class PublicPagesTests(UiTestBase):
    def test_home_lists_doctors(self):
        self.gateway()
        r = self.client.get("/")
        self.assertContains(r, "Sehatii")
        self.assertContains(r, "Dr Amine Benali")
        self.assertIn("X-Sehatii-Instance", r)

    def test_doctor_page_shows_slots_with_encoded_links(self):
        self.gateway()
        r = self.client.get("/medecins/3/?date=2030-01-06")
        self.assertContains(r, "09:00")
        self.assertContains(r, "/medecins/3/reserver/?start=2030-01-06T09%3A00%3A00%2B01%3A00")

    def test_api_down_shows_friendly_page(self):
        self.gateway({("GET", "/api/directory/specialties/"): requests.ConnectionError("down")})
        r = self.client.get("/")
        self.assertEqual(r.status_code, 503)
        self.assertContains(r, "Service momentanément indisponible", status_code=503)

    def test_gateway_503_shows_friendly_page(self):
        self.gateway({("GET", "/api/directory/doctors/3/"): FakeResponse(503, ValueError())})
        r = self.client.get("/medecins/3/")
        self.assertContains(r, "Service momentanément indisponible", status_code=503)


class AuthPagesTests(UiTestBase):
    def test_login_stores_tokens_in_session(self):
        gw = self.gateway({("POST", "/api/auth/token/"): FakeResponse(200, {"access": fake_jwt("DOCTOR", 12), "refresh": "r1"})})
        r = self.client.post("/connexion/", {"email": "dr@sehatii.demo", "password": "x" * 8})
        self.assertRedirects(r, "/agenda/", fetch_redirect_response=False)
        self.assertEqual(self.client.session["role"], "DOCTOR")
        self.assertEqual(self.client.session["user_id"], 12)
        self.assertEqual(self.client.session["refresh"], "r1")
        self.assertEqual(gw.called("POST", "/api/auth/token/")[0][2]["email"], "dr@sehatii.demo")

    def test_login_failure_message(self):
        self.gateway({("POST", "/api/auth/token/"): FakeResponse(401, {"detail": "No active account"})})
        r = self.client.post("/connexion/", {"email": "a@b.dz", "password": "wrongpass"})
        self.assertContains(r, "Email ou mot de passe incorrect")
        self.assertNotIn("access", self.client.session)

    def test_login_next_is_safe(self):
        self.gateway({("POST", "/api/auth/token/"): FakeResponse(200, {"access": fake_jwt(), "refresh": "r"})})
        r = self.client.post("/connexion/", {"email": "a@b.dz", "password": "12345678", "next": "https://evil.test/"})
        self.assertRedirects(r, "/mes-rendez-vous/", fetch_redirect_response=False)

    def test_register_then_logged_in(self):
        gw = self.gateway({
            ("POST", "/api/auth/register/"): FakeResponse(201, {"id": 9}),
            ("POST", "/api/auth/token/"): FakeResponse(200, {"access": fake_jwt(user_id=9), "refresh": "r"}),
        })
        r = self.client.post("/inscription/", {"full_name": "Nour", "email": "n@t.dz", "phone": "",
                                               "password": "12345678", "password2": "12345678"})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(self.client.session["user_id"], 9)
        self.assertNotIn("password2", gw.called("POST", "/api/auth/register/")[0][2])

    def test_register_api_errors_shown(self):
        self.gateway({("POST", "/api/auth/register/"): FakeResponse(400, {"email": ["Un compte existe déjà avec cet email."]})})
        r = self.client.post("/inscription/", {"full_name": "N", "email": "n@t.dz", "password": "12345678", "password2": "12345678"})
        self.assertContains(r, "Un compte existe déjà")

    def test_logout_is_post_only(self):
        self.gateway()
        self.login_as()
        self.assertEqual(self.client.get("/deconnexion/").status_code, 405)
        self.client.post("/deconnexion/")
        self.assertNotIn("access", self.client.session)


class ProtectionTests(UiTestBase):
    def test_protected_pages_redirect_to_login(self):
        self.gateway()
        for url in ["/mes-rendez-vous/", "/agenda/", "/disponibilites/", "/notifications/", "/admin-portal/medecins/", "/systeme/"]:
            r = self.client.get(url)
            self.assertEqual(r.status_code, 302, url)
            self.assertTrue(r["Location"].startswith("/connexion/?next="), url)

    def test_wrong_role_redirected_home(self):
        self.gateway()
        self.login_as("PATIENT")
        r = self.client.get("/admin-portal/medecins/")
        self.assertRedirects(r, "/", fetch_redirect_response=False)

    def test_badge_shows_unread(self):
        self.gateway()
        self.login_as("PATIENT")
        r = self.client.get("/mes-rendez-vous/")
        self.assertContains(r, '<span class="badge">2</span>', html=True)

    def test_refresh_on_401_then_retry(self):
        new_access = fake_jwt(user_id=7, name="Refreshed")
        state = {"n": 0}

        def appointments(json=None, headers=None):
            state["n"] += 1
            if headers.get("Authorization") == f"Bearer {new_access}":
                return FakeResponse(200, {"count": 0, "next": None, "results": []})
            return FakeResponse(401, {"detail": "expired"})

        gw = self.gateway({
            ("GET", "/api/booking/appointments/"): appointments,
            ("POST", "/api/auth/token/refresh/"): FakeResponse(200, {"access": new_access}),
        })
        self.login_as("PATIENT")
        r = self.client.get("/mes-rendez-vous/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(len(gw.called("POST", "/api/auth/token/refresh/")), 1)
        self.assertEqual(self.client.session["access"], new_access)

    def test_refresh_failure_logs_out(self):
        self.gateway({
            ("GET", "/api/booking/appointments/"): FakeResponse(401, {"detail": "expired"}),
            ("POST", "/api/auth/token/refresh/"): FakeResponse(401, {"detail": "invalid"}),
        })
        self.login_as("PATIENT")
        r = self.client.get("/mes-rendez-vous/")
        self.assertEqual(r.status_code, 302)
        self.assertTrue(r["Location"].startswith("/connexion/"))
        self.assertNotIn("access", self.client.session)


class BookingFlowTests(UiTestBase):
    START = "2030-01-06T09:00:00+01:00"

    def test_anonymous_asked_to_login(self):
        self.gateway()
        r = self.client.get(f"/medecins/3/reserver/?start={self.START.replace('+', '%2B')}")
        self.assertEqual(r.status_code, 302)
        self.assertIn("/connexion/?next=", r["Location"])

    def test_confirmation_page_and_post_to_api(self):
        gw = self.gateway({("POST", "/api/booking/appointments/"): FakeResponse(201, {"id": 1})})
        self.login_as("PATIENT")
        r = self.client.get("/medecins/3/reserver/", {"start": self.START})
        self.assertContains(r, "Confirmer")
        self.assertContains(r, "09:00")
        r = self.client.post("/medecins/3/reserver/", {"start_at": self.START})
        self.assertRedirects(r, "/mes-rendez-vous/", fetch_redirect_response=False)
        call = gw.called("POST", "/api/booking/appointments/")[0]
        self.assertEqual(call[2], {"doctor_id": 3, "start_at": self.START})
        self.assertTrue(call[3]["Authorization"].startswith("Bearer "))

    def test_slot_taken_message(self):
        self.gateway({("POST", "/api/booking/appointments/"): FakeResponse(409, {"code": "SLOT_TAKEN"})})
        self.login_as("PATIENT")
        r = self.client.post("/medecins/3/reserver/", {"start_at": self.START}, follow=True)
        self.assertContains(r, "Ce créneau vient d&#x27;être réservé")

    def test_doctor_cannot_book(self):
        self.gateway()
        self.login_as("DOCTOR", 12)
        r = self.client.get("/medecins/3/reserver/", {"start": self.START})
        self.assertRedirects(r, "/medecins/3/", fetch_redirect_response=False)

    def test_doctor_cancel_sends_reason(self):
        gw = self.gateway({("POST", "/api/booking/appointments/5/cancel/"): FakeResponse(200, {})})
        self.login_as("DOCTOR", 12)
        r = self.client.post("/rendez-vous/5/annuler/", {"reason": "Urgence"})
        self.assertRedirects(r, "/agenda/", fetch_redirect_response=False)
        self.assertEqual(gw.called("POST", "/api/booking/appointments/5/cancel/")[0][2], {"reason": "Urgence"})


class AdminTests(UiTestBase):
    form = {"full_name": "Nadia Amrani", "email": "dr.nadia@sehatii.demo", "phone": "0550", "password": "12345678",
            "specialty": "cardiologie", "wilaya": "16", "address": "Rue 1", "consultation_fee_dzd": "2500",
            "slot_minutes": "30"}

    def test_create_doctor_calls_both_apis(self):
        gw = self.gateway({
            ("POST", "/api/auth/accounts/"): FakeResponse(201, {"id": 44}),
            ("POST", "/api/directory/doctors/"): FakeResponse(201, {"id": 9}),
        })
        self.login_as("ADMIN", 1)
        r = self.client.post("/admin-portal/medecins/", self.form)
        self.assertRedirects(r, "/admin-portal/medecins/", fetch_redirect_response=False)
        account_call = gw.called("POST", "/api/auth/accounts/")[0][2]
        self.assertEqual(account_call["role"], "DOCTOR")
        profile_call = gw.called("POST", "/api/directory/doctors/")[0][2]
        self.assertEqual(profile_call["account_id"], 44)
        self.assertEqual(profile_call["wilaya"], 16)

    def test_profile_failure_offers_retry(self):
        self.gateway({
            ("POST", "/api/auth/accounts/"): FakeResponse(201, {"id": 44}),
            ("POST", "/api/directory/doctors/"): FakeResponse(400, {"account_id": ["exists"]}),
        })
        self.login_as("ADMIN", 1)
        r = self.client.post("/admin-portal/medecins/", self.form)
        self.assertRedirects(r, "/admin-portal/medecins/profil/44/", fetch_redirect_response=False)

    def test_deactivate_updates_profile_and_account(self):
        gw = self.gateway({
            ("PATCH", "/api/directory/doctors/3/"): FakeResponse(200, {"id": 3, "account_id": 12}),
            ("PATCH", "/api/auth/accounts/12/"): FakeResponse(200, {"id": 12}),
        })
        self.login_as("ADMIN", 1)
        self.client.post("/admin-portal/medecins/3/statut/", {"is_active": "0"})
        self.assertEqual(gw.called("PATCH", "/api/directory/doctors/3/")[0][2], {"is_active": False})
        self.assertEqual(gw.called("PATCH", "/api/auth/accounts/12/")[0][2], {"is_active": False})

    @mock.patch("portal.views._tcp_ok", return_value=True)
    @mock.patch("portal.views.requests.get")
    def test_system_page_reads_consul(self, consul_get, _tcp):
        def fake(url, timeout=None):
            if url.endswith("/v1/status/leader"):
                return FakeResponse(200, "10.0.0.1:8300")
            if url.endswith("/v1/catalog/services"):
                return FakeResponse(200, {"consul": [], "directory": []})
            return FakeResponse(200, [
                {"Node": {"Node": "n1", "Address": "10.0.0.1"}, "Service": {"ID": "directory-10.0.0.3-8002", "Address": "10.0.0.3", "Port": 8002},
                 "Checks": [{"Status": "passing"}]},
                {"Node": {"Node": "n1", "Address": "10.0.0.1"}, "Service": {"ID": "directory-10.0.0.3-8012", "Address": "10.0.0.3", "Port": 8012},
                 "Checks": [{"Status": "critical"}]},
            ])

        consul_get.side_effect = fake
        self.gateway()
        self.login_as("ADMIN", 1)
        r = self.client.get("/systeme/")
        self.assertContains(r, "10.0.0.3:8002")
        self.assertContains(r, "critical")
        self.assertContains(r, "leader 10.0.0.1:8300")
