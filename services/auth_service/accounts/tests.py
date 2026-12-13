import jwt
from django.contrib.auth.models import Group
from django.test import override_settings
from rest_framework.test import APITestCase

from .models import Account, Role
from .signals import create_first_admin


class AuthTestBase(APITestCase):
    password = "motdepasse123"

    def make(self, email, role=Role.PATIENT, **extra):
        return Account.objects.create_user(email, self.password, full_name=email.split("@")[0], role=role, **extra)

    def login(self, email, password=None):
        return self.client.post("/api/auth/token/", {"email": email, "password": password or self.password}, format="json")

    def auth_as(self, account):
        access = self.login(account.email).data["access"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")


class RegisterTests(AuthTestBase):
    def test_register_creates_patient(self):
        r = self.client.post(
            "/api/auth/register/",
            {"email": "Amina@Example.com", "full_name": "Amina B", "phone": "0555", "password": "12345678"},
            format="json",
        )
        self.assertEqual(r.status_code, 201, r.data)
        self.assertNotIn("password", r.data)
        account = Account.objects.get(email="amina@example.com")
        self.assertEqual(account.role, Role.PATIENT)
        self.assertEqual(list(account.groups.values_list("name", flat=True)), ["PATIENT"])

    def test_register_cannot_choose_role(self):
        r = self.client.post(
            "/api/auth/register/",
            {"email": "x@example.com", "full_name": "X", "password": "12345678", "role": "ADMIN"},
            format="json",
        )
        self.assertEqual(r.status_code, 201)
        self.assertEqual(Account.objects.get(email="x@example.com").role, Role.PATIENT)

    def test_duplicate_email_400(self):
        self.make("dup@example.com")
        r = self.client.post(
            "/api/auth/register/", {"email": "dup@example.com", "full_name": "D", "password": "12345678"}, format="json"
        )
        self.assertEqual(r.status_code, 400)
        self.assertIn("email", r.data)

    def test_short_password_400(self):
        r = self.client.post(
            "/api/auth/register/", {"email": "s@example.com", "full_name": "S", "password": "1234567"}, format="json"
        )
        self.assertEqual(r.status_code, 400)
        self.assertIn("password", r.data)


class TokenTests(AuthTestBase):
    def test_token_has_role_claim_and_rs256(self):
        self.make("doc@example.com", role=Role.DOCTOR)
        r = self.login("doc@example.com")
        self.assertEqual(r.status_code, 200)
        self.assertIn("refresh", r.data)
        header = jwt.get_unverified_header(r.data["access"])
        self.assertEqual(header["alg"], "RS256")
        public_key = self.client.get("/api/auth/public-key/").data["public_key"]
        claims = jwt.decode(r.data["access"], public_key, algorithms=["RS256"])
        self.assertEqual(claims["role"], "DOCTOR")
        self.assertEqual(claims["email"], "doc@example.com")
        self.assertIn("full_name", claims)

    def test_wrong_password_401(self):
        self.make("p@example.com")
        self.assertEqual(self.login("p@example.com", "mauvais-mdp").status_code, 401)

    def test_inactive_account_401(self):
        self.make("off@example.com", is_active=False)
        self.assertEqual(self.login("off@example.com").status_code, 401)

    def test_refresh_gives_new_access(self):
        self.make("r@example.com")
        refresh = self.login("r@example.com").data["refresh"]
        r = self.client.post("/api/auth/token/refresh/", {"refresh": refresh}, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertIn("access", r.data)

    def test_me(self):
        account = self.make("me@example.com")
        self.assertEqual(self.client.get("/api/auth/me/").status_code, 401)
        self.auth_as(account)
        r = self.client.get("/api/auth/me/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["email"], "me@example.com")
        self.assertNotIn("password", r.data)

    def test_public_key(self):
        r = self.client.get("/api/auth/public-key/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["alg"], "RS256")
        self.assertIn("BEGIN PUBLIC KEY", r.data["public_key"])

    def test_health_and_instance_header(self):
        r = self.client.get("/health/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["status"], "ok")
        self.assertIn("X-Sehatii-Instance", r)


class AccountViewSetTests(AuthTestBase):
    def setUp(self):
        self.admin = self.make("admin@example.com", role=Role.ADMIN, is_staff=True)
        self.patient = self.make("pat@example.com")

    def test_anonymous_401(self):
        self.assertEqual(self.client.get("/api/auth/accounts/").status_code, 401)

    def test_patient_403(self):
        self.auth_as(self.patient)
        self.assertEqual(self.client.get("/api/auth/accounts/").status_code, 403)

    def test_admin_list_and_filter(self):
        self.make("doc@example.com", role=Role.DOCTOR)
        self.auth_as(self.admin)
        r = self.client.get("/api/auth/accounts/?role=DOCTOR")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["count"], 1)
        self.assertEqual(r.data["results"][0]["email"], "doc@example.com")

    def test_admin_creates_doctor(self):
        self.auth_as(self.admin)
        r = self.client.post(
            "/api/auth/accounts/",
            {"email": "newdoc@example.com", "full_name": "Dr New", "password": "12345678", "role": "DOCTOR"},
            format="json",
        )
        self.assertEqual(r.status_code, 201, r.data)
        doc = Account.objects.get(email="newdoc@example.com")
        self.assertTrue(doc.check_password("12345678"))
        self.assertEqual(doc.groups.get().name, "DOCTOR")

    def test_admin_create_requires_password(self):
        self.auth_as(self.admin)
        r = self.client.post("/api/auth/accounts/", {"email": "a@b.com", "full_name": "A", "role": "DOCTOR"}, format="json")
        self.assertEqual(r.status_code, 400)

    def test_admin_deactivates_and_changes_role(self):
        self.auth_as(self.admin)
        r = self.client.patch(f"/api/auth/accounts/{self.patient.id}/", {"is_active": False, "role": "DOCTOR"}, format="json")
        self.assertEqual(r.status_code, 200, r.data)
        self.patient.refresh_from_db()
        self.assertFalse(self.patient.is_active)
        self.assertEqual(self.patient.groups.get().name, "DOCTOR")

    def test_destroy_refused_405(self):
        self.auth_as(self.admin)
        r = self.client.delete(f"/api/auth/accounts/{self.patient.id}/")
        self.assertEqual(r.status_code, 405)
        self.assertTrue(Account.objects.filter(pk=self.patient.pk).exists())

    def test_admin_without_group_permissions_403(self):
        # DjangoModelPermissions: an ADMIN role without the ADMIN group's perms is refused.
        self.admin.groups.clear()
        self.auth_as(self.admin)
        r = self.client.post(
            "/api/auth/accounts/", {"email": "z@z.com", "full_name": "Z", "password": "12345678"}, format="json"
        )
        self.assertEqual(r.status_code, 403)


class BootstrapTests(AuthTestBase):
    def test_groups_created_by_post_migrate(self):
        names = set(Group.objects.values_list("name", flat=True))
        self.assertTrue({"ADMIN", "DOCTOR", "PATIENT"} <= names)
        admin_perms = set(Group.objects.get(name="ADMIN").permissions.values_list("codename", flat=True))
        self.assertEqual(admin_perms, {"add_account", "change_account", "delete_account", "view_account"})
        self.assertEqual(
            set(Group.objects.get(name="PATIENT").permissions.values_list("codename", flat=True)), {"view_account"}
        )

    @override_settings(FIRST_ADMIN_EMAIL="Boss@Sehatii.dz", FIRST_ADMIN_PASSWORD="admin-pass-123")
    def test_first_admin_idempotent(self):
        first = create_first_admin()
        self.assertIsNotNone(first)
        self.assertEqual(first.role, Role.ADMIN)
        self.assertTrue(first.is_staff)
        self.assertIsNone(create_first_admin())
        self.assertEqual(Account.objects.filter(email="boss@sehatii.dz").count(), 1)
