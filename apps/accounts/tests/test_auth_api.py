import re

from django.contrib.auth import get_user_model
from django.core import mail
from django.core.cache import cache
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

User = get_user_model()
PASSWORD = "Sturdy-Pass-2026"


def make_user(email="amina@example.com", password=PASSWORD, **extra):
    extra.setdefault("first_name", "Amina")
    extra.setdefault("last_name", "Otieno")
    return User.objects.create_user(email=email, password=password, **extra)


class AuthTestCase(TestCase):
    def setUp(self):
        cache.clear()  # reset rate-limit counters between tests
        self.client = APIClient()


class RegisterTests(AuthTestCase):
    url = "/api/auth/register/"

    def payload(self, **overrides):
        data = {
            "first_name": "Brian",
            "last_name": "Kamau",
            "email": "Brian@Example.com",
            "phone_number": "+254712345678",
            "password": PASSWORD,
            "password_confirm": PASSWORD,
        }
        data.update(overrides)
        return data

    def test_register_creates_user_and_logs_in(self):
        res = self.client.post(self.url, self.payload(), format="json")
        self.assertEqual(res.status_code, 201)
        self.assertEqual(res.json()["user"]["email"], "brian@example.com")
        self.assertNotIn("password", res.json()["user"])
        session = self.client.get("/api/auth/session/").json()
        self.assertTrue(session["is_authenticated"])

    def test_duplicate_email_is_rejected_case_insensitively(self):
        make_user(email="brian@example.com")
        res = self.client.post(self.url, self.payload(email="BRIAN@example.com"), format="json")
        self.assertEqual(res.status_code, 400)
        self.assertIn("email", res.json())

    def test_weak_password_is_rejected(self):
        res = self.client.post(self.url, self.payload(password="12345", password_confirm="12345"), format="json")
        self.assertEqual(res.status_code, 400)
        self.assertIn("password", res.json())
        self.assertFalse(User.objects.exists())

    def test_password_mismatch_is_rejected(self):
        res = self.client.post(self.url, self.payload(password_confirm="Different-Pass-2026"), format="json")
        self.assertEqual(res.status_code, 400)
        self.assertIn("password_confirm", res.json())

    def test_cannot_register_as_staff(self):
        res = self.client.post(self.url, self.payload(is_staff=True, is_superuser=True), format="json")
        self.assertEqual(res.status_code, 201)
        user = User.objects.get(email="brian@example.com")
        self.assertFalse(user.is_staff or user.is_superuser)

    def test_invalid_phone_is_rejected(self):
        res = self.client.post(self.url, self.payload(phone_number="call me"), format="json")
        self.assertEqual(res.status_code, 400)
        self.assertIn("phone_number", res.json())


class LoginLogoutTests(AuthTestCase):
    def setUp(self):
        super().setUp()
        self.user = make_user()

    def test_login_success_is_case_insensitive_on_email(self):
        res = self.client.post("/api/auth/login/", {"email": "AMINA@example.com", "password": PASSWORD}, format="json")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["user"]["email"], "amina@example.com")

    def test_wrong_password_and_unknown_email_give_same_message(self):
        wrong = self.client.post("/api/auth/login/", {"email": "amina@example.com", "password": "nope"}, format="json")
        unknown = self.client.post("/api/auth/login/", {"email": "ghost@example.com", "password": "nope"}, format="json")
        self.assertEqual(wrong.status_code, 400)
        self.assertEqual(wrong.json(), unknown.json())

    def test_inactive_user_cannot_log_in(self):
        self.user.is_active = False
        self.user.save()
        res = self.client.post("/api/auth/login/", {"email": "amina@example.com", "password": PASSWORD}, format="json")
        self.assertEqual(res.status_code, 400)

    def test_logout_ends_session(self):
        self.client.post("/api/auth/login/", {"email": "amina@example.com", "password": PASSWORD}, format="json")
        self.assertEqual(self.client.post("/api/auth/logout/").status_code, 204)
        self.assertFalse(self.client.get("/api/auth/session/").json()["is_authenticated"])

    def test_login_is_rate_limited(self):
        for _ in range(10):
            self.client.post("/api/auth/login/", {"email": "amina@example.com", "password": "wrong"}, format="json")
        res = self.client.post("/api/auth/login/", {"email": "amina@example.com", "password": PASSWORD}, format="json")
        self.assertEqual(res.status_code, 429)


class CsrfTests(AuthTestCase):
    """Login must require a CSRF token even though the user is anonymous."""

    def test_login_without_csrf_token_is_refused(self):
        make_user()
        client = APIClient(enforce_csrf_checks=True)
        res = client.post("/api/auth/login/", {"email": "amina@example.com", "password": PASSWORD}, format="json")
        self.assertEqual(res.status_code, 403)

    def test_login_with_csrf_token_succeeds(self):
        make_user()
        client = APIClient(enforce_csrf_checks=True)
        client.get("/api/auth/csrf/")
        token = client.cookies["csrftoken"].value
        res = client.post(
            "/api/auth/login/",
            {"email": "amina@example.com", "password": PASSWORD},
            format="json",
            HTTP_X_CSRFTOKEN=token,
        )
        self.assertEqual(res.status_code, 200)

    def _login_with_origin(self, origin):
        make_user()
        client = APIClient(enforce_csrf_checks=True)
        client.get("/api/auth/csrf/")
        return client.post(
            "/api/auth/login/",
            {"email": "amina@example.com", "password": PASSWORD},
            format="json",
            HTTP_X_CSRFTOKEN=client.cookies["csrftoken"].value,
            HTTP_ORIGIN=origin,
        )

    @override_settings(CSRF_TRUSTED_ORIGINS=["http://localhost:5173"])
    def test_trusted_frontend_origin_is_accepted(self):
        """Browsers send an Origin header; the dev frontend's origin must pass."""
        self.assertEqual(self._login_with_origin("http://localhost:5173").status_code, 200)

    @override_settings(CSRF_TRUSTED_ORIGINS=["http://localhost:5173"])
    def test_foreign_origin_is_refused_even_with_token(self):
        self.assertEqual(self._login_with_origin("https://evil.example").status_code, 403)


class SessionAndProfileTests(AuthTestCase):
    def setUp(self):
        super().setUp()
        self.user = make_user(phone_number="+254700000001")

    def test_session_when_anonymous(self):
        res = self.client.get("/api/auth/session/")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json(), {"is_authenticated": False, "user": None})

    def test_profile_requires_login(self):
        self.assertEqual(self.client.get("/api/accounts/profile/").status_code, 403)

    def test_update_profile(self):
        self.client.force_authenticate(self.user)
        res = self.client.patch("/api/accounts/profile/", {"first_name": "Amina J.", "phone_number": "+254711111111"}, format="json")
        self.assertEqual(res.status_code, 200)
        self.user.refresh_from_db()
        self.assertEqual(self.user.first_name, "Amina J.")
        self.assertEqual(self.user.phone_number, "+254711111111")

    def test_profile_update_ignores_protected_fields(self):
        self.client.force_authenticate(self.user)
        self.client.patch(
            "/api/accounts/profile/",
            {"email": "hijack@example.com", "is_staff": True, "is_superuser": True},
            format="json",
        )
        self.user.refresh_from_db()
        self.assertEqual(self.user.email, "amina@example.com")
        self.assertFalse(self.user.is_staff or self.user.is_superuser)

    def test_blank_name_rejected(self):
        self.client.force_authenticate(self.user)
        res = self.client.patch("/api/accounts/profile/", {"first_name": ""}, format="json")
        self.assertEqual(res.status_code, 400)


class PasswordChangeTests(AuthTestCase):
    def setUp(self):
        super().setUp()
        self.user = make_user()
        self.client.post("/api/auth/login/", {"email": "amina@example.com", "password": PASSWORD}, format="json")

    def test_wrong_current_password(self):
        res = self.client.post(
            "/api/auth/password/change/",
            {"current_password": "wrong", "new_password": "Brand-New-Pass-77"},
            format="json",
        )
        self.assertEqual(res.status_code, 400)
        self.assertIn("current_password", res.json())

    def test_change_password_keeps_session(self):
        res = self.client.post(
            "/api/auth/password/change/",
            {"current_password": PASSWORD, "new_password": "Brand-New-Pass-77"},
            format="json",
        )
        self.assertEqual(res.status_code, 200)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("Brand-New-Pass-77"))
        self.assertTrue(self.client.get("/api/auth/session/").json()["is_authenticated"])


@override_settings(SITE_URL="https://app.safedeal.test")
class PasswordResetTests(AuthTestCase):
    def setUp(self):
        super().setUp()
        self.user = make_user()

    def request_reset(self, email):
        return self.client.post("/api/auth/password/reset/", {"email": email}, format="json")

    def extract_link(self):
        match = re.search(r"/reset-password/([^/\s]+)/([^/\s]+)", mail.outbox[-1].body)
        return match.group(1), match.group(2)

    def test_reset_email_uses_configured_site_url(self):
        res = self.request_reset("amina@example.com")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("https://app.safedeal.test/reset-password/", mail.outbox[0].body)

    def test_unknown_email_gets_same_response_and_no_email(self):
        known = self.request_reset("amina@example.com").json()
        unknown = self.request_reset("ghost@example.com").json()
        self.assertEqual(known, unknown)
        self.assertEqual(len(mail.outbox), 1)

    def test_reset_confirm_sets_password_and_link_works_once(self):
        self.request_reset("amina@example.com")
        uid, token = self.extract_link()
        url = "/api/auth/password/reset/confirm/"
        body = {"uid": uid, "token": token, "new_password": "Reset-Pass-2026!"}

        self.assertEqual(self.client.post(url, body, format="json").status_code, 200)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("Reset-Pass-2026!"))

        reused = self.client.post(url, {**body, "new_password": "Another-Pass-2026!"}, format="json")
        self.assertEqual(reused.status_code, 400)

    def test_invalid_token_rejected(self):
        self.request_reset("amina@example.com")
        uid, _ = self.extract_link()
        res = self.client.post(
            "/api/auth/password/reset/confirm/",
            {"uid": uid, "token": "bad-token", "new_password": "Reset-Pass-2026!"},
            format="json",
        )
        self.assertEqual(res.status_code, 400)

    def test_weak_new_password_rejected(self):
        self.request_reset("amina@example.com")
        uid, token = self.extract_link()
        res = self.client.post(
            "/api/auth/password/reset/confirm/",
            {"uid": uid, "token": token, "new_password": "123"},
            format="json",
        )
        self.assertEqual(res.status_code, 400)
        self.assertIn("new_password", res.json())
