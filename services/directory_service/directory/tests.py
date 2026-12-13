from datetime import time

from rest_framework.test import APITestCase

from sehatii_common.testing import bearer

from .models import DoctorProfile, Specialty, WeeklyAvailability, Wilaya


class DirectoryTestBase(APITestCase):
    def setUp(self):
        self.cardio = Specialty.objects.get(code="cardiologie")
        self.pedia = Specialty.objects.get(code="pediatrie")
        self.alger = Wilaya.objects.get(code=16)
        self.oran = Wilaya.objects.get(code=31)
        self.doc = DoctorProfile.objects.create(
            account_id=100, full_name="Amine Benali", specialty=self.cardio, wilaya=self.alger
        )
        self.doc2 = DoctorProfile.objects.create(
            account_id=101, full_name="Sara Khelifi", specialty=self.pedia, wilaya=self.oran
        )
        self.admin = bearer(1, "ADMIN")
        self.doctor = bearer(100, "DOCTOR")
        self.doctor2 = bearer(101, "DOCTOR")
        self.patient = bearer(7, "PATIENT")


class ReferenceDataTests(DirectoryTestBase):
    def test_58_wilayas_and_specialties(self):
        r = self.client.get("/api/directory/wilayas/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(len(r.data), 58)
        self.assertEqual(r.data[34]["name"], "Boumerdès")
        r = self.client.get("/api/directory/specialties/")
        self.assertGreaterEqual(len(r.data), 12)


class SearchTests(DirectoryTestBase):
    def test_filters(self):
        r = self.client.get("/api/directory/doctors/?specialty=cardiologie")
        self.assertEqual([d["full_name"] for d in r.data["results"]], ["Amine Benali"])
        r = self.client.get("/api/directory/doctors/?wilaya=31")
        self.assertEqual([d["full_name"] for d in r.data["results"]], ["Sara Khelifi"])
        r = self.client.get("/api/directory/doctors/?q=khel")
        self.assertEqual(r.data["count"], 1)

    def test_pagination(self):
        for i in range(12):
            DoctorProfile.objects.create(account_id=200 + i, full_name=f"Doc {i:02d}", specialty=self.cardio, wilaya=self.alger)
        r = self.client.get("/api/directory/doctors/")
        self.assertEqual(r.data["count"], 14)
        self.assertEqual(len(r.data["results"]), 10)
        self.assertIsNotNone(r.data["next"])

    def test_inactive_hidden(self):
        self.doc2.is_active = False
        self.doc2.save()
        r = self.client.get("/api/directory/doctors/")
        self.assertEqual(r.data["count"], 1)
        self.assertEqual(self.client.get(f"/api/directory/doctors/{self.doc2.id}/").status_code, 404)
        # The admin sees it with ?all=1 and in retrieve.
        r = self.client.get("/api/directory/doctors/?all=1", **self.admin)
        self.assertEqual(r.data["count"], 2)
        self.assertEqual(self.client.get(f"/api/directory/doctors/{self.doc2.id}/", **self.admin).status_code, 200)

    def test_profile_with_availabilities(self):
        WeeklyAvailability.objects.create(doctor=self.doc, weekday=6, start_time=time(9), end_time=time(12))
        r = self.client.get(f"/api/directory/doctors/{self.doc.id}/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["slot_minutes"], 30)
        self.assertEqual(r.data["specialty_name"], "Cardiologie")
        self.assertEqual(r.data["availabilities"][0]["weekday_name"], "Dimanche")

    def test_instance_header(self):
        r = self.client.get("/api/directory/specialties/")
        self.assertIn("X-Sehatii-Instance", r)


class AdminTests(DirectoryTestBase):
    payload = {"account_id": 300, "full_name": "Nadia Amrani", "specialty": "dermatologie", "wilaya": 35,
               "consultation_fee_dzd": "2500.00"}

    def test_admin_creates(self):
        r = self.client.post("/api/directory/doctors/", self.payload, format="json", **self.admin)
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(r.data["wilaya_name"], "Boumerdès")

    def test_duplicate_account_id_400(self):
        r = self.client.post("/api/directory/doctors/", {**self.payload, "account_id": 100}, format="json", **self.admin)
        self.assertEqual(r.status_code, 400)

    def test_doctor_and_anonymous_cannot_create(self):
        self.assertEqual(self.client.post("/api/directory/doctors/", self.payload, format="json", **self.doctor).status_code, 403)
        self.assertEqual(self.client.post("/api/directory/doctors/", self.payload, format="json").status_code, 401)

    def test_admin_deactivates(self):
        r = self.client.patch(f"/api/directory/doctors/{self.doc.id}/", {"is_active": False}, format="json", **self.admin)
        self.assertEqual(r.status_code, 200)
        self.doc.refresh_from_db()
        self.assertFalse(self.doc.is_active)

    def test_by_account(self):
        r = self.client.get("/api/directory/doctors/by-account/101/", **self.admin)
        self.assertEqual(r.data["id"], self.doc2.id)
        self.assertEqual(self.client.get("/api/directory/doctors/by-account/999/", **self.admin).status_code, 404)
        self.assertEqual(self.client.get("/api/directory/doctors/by-account/101/", **self.patient).status_code, 403)


class DoctorSelfTests(DirectoryTestBase):
    def test_me(self):
        r = self.client.get("/api/directory/doctors/me/", **self.doctor)
        self.assertEqual(r.data["id"], self.doc.id)
        self.assertEqual(self.client.get("/api/directory/doctors/me/", **self.patient).status_code, 403)

    def test_me_patch_limited_fields(self):
        r = self.client.patch(
            "/api/directory/doctors/me/",
            {"bio": "Cardiologue", "consultation_fee_dzd": "3000", "is_active": False, "full_name": "Hack"},
            format="json", **self.doctor,
        )
        self.assertEqual(r.status_code, 200, r.data)
        self.doc.refresh_from_db()
        self.assertEqual(self.doc.bio, "Cardiologue")
        self.assertTrue(self.doc.is_active)
        self.assertEqual(self.doc.full_name, "Amine Benali")

    def test_slot_change_must_divide_windows(self):
        WeeklyAvailability.objects.create(doctor=self.doc, weekday=0, start_time=time(9), end_time=time(10, 30))
        r = self.client.patch("/api/directory/doctors/me/", {"slot_minutes": 60}, format="json", **self.doctor)
        self.assertEqual(r.status_code, 400)
        r = self.client.patch("/api/directory/doctors/me/", {"slot_minutes": 15}, format="json", **self.doctor)
        self.assertEqual(r.status_code, 200)


class AvailabilityTests(DirectoryTestBase):
    url = "/api/directory/availability/"

    def add(self, who, weekday, start, end):
        return self.client.post(self.url, {"weekday": weekday, "start_time": start, "end_time": end}, format="json", **who)

    def test_crud_own_only(self):
        r = self.add(self.doctor, 6, "09:00", "12:00")
        self.assertEqual(r.status_code, 201, r.data)
        wid = r.data["id"]
        self.add(self.doctor2, 6, "09:00", "12:00")
        r = self.client.get(self.url, **self.doctor)
        self.assertEqual(len(r.data), 1)
        # Another doctor can't see or delete it.
        self.assertEqual(self.client.delete(f"{self.url}{wid}/", **self.doctor2).status_code, 404)
        self.assertEqual(self.client.delete(f"{self.url}{wid}/", **self.doctor).status_code, 204)

    def test_role_checks(self):
        self.assertEqual(self.client.get(self.url).status_code, 401)
        self.assertEqual(self.client.get(self.url, **self.patient).status_code, 403)

    def test_start_before_end(self):
        self.assertEqual(self.add(self.doctor, 0, "12:00", "09:00").status_code, 400)

    def test_alignment(self):
        r = self.add(self.doctor, 0, "09:00", "09:45")
        self.assertEqual(r.status_code, 400)
        self.assertIn("multiple", str(r.data))

    def test_overlap(self):
        self.assertEqual(self.add(self.doctor, 0, "09:00", "12:00").status_code, 201)
        self.assertEqual(self.add(self.doctor, 0, "11:00", "13:00").status_code, 400)
        self.assertEqual(self.add(self.doctor, 0, "12:00", "13:00").status_code, 201)  # touching is fine
        self.assertEqual(self.add(self.doctor, 1, "09:00", "12:00").status_code, 201)  # other day

    def test_update_excludes_itself(self):
        wid = self.add(self.doctor, 0, "09:00", "12:00").data["id"]
        r = self.client.patch(f"{self.url}{wid}/", {"end_time": "11:00"}, format="json", **self.doctor)
        self.assertEqual(r.status_code, 200, r.data)

    def test_expired_or_forged_token_401(self):
        from sehatii_common.testing import make_token

        expired = make_token(100, "DOCTOR", lifetime=-10)
        self.assertEqual(self.client.get(self.url, HTTP_AUTHORIZATION=f"Bearer {expired}").status_code, 401)
        self.assertEqual(self.client.get(self.url, HTTP_AUTHORIZATION="Bearer abc.def.ghi").status_code, 401)
