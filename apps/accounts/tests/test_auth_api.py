import re

from django.contrib.auth import get_user_model
from django.core import mail
from django.core.cache import cache
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

User = get_user_model()
PASSWORD = "Sturdy-Pass-2026"


def emailed_code():
    """The 6-digit code from the most recent email the tests "sent"."""
    return re.search(r"^\s+(\d{6})$", mail.outbox[-1].body, re.M).group(1)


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
            "role": "buyer",
            "password": PASSWORD,
            "password_confirm": PASSWORD,
        }
        data.update(overrides)
        return data

    def test_register_emails_a_code_and_signs_in_only_after_it(self):
        res = self.client.post(self.url, self.payload(), format="json")
        self.assertEqual(res.status_code, 201)
        self.assertEqual(res.json()["verification"]["purpose"], "verify_email")
        self.assertEqual(res.json()["verification"]["email"], "b•••@example.com")
        self.assertEqual(mail.outbox[-1].to, ["brian@example.com"])
        session = self.client.get("/api/auth/session/").json()
        self.assertFalse(session["is_authenticated"])  # not yet!
        self.assertEqual(session["pending_verification"]["purpose"], "verify_email")
        self.assertFalse(User.objects.get(email="brian@example.com").email_verified)

        res = self.client.post("/api/auth/code/verify/", {"code": emailed_code()}, format="json")
        self.assertEqual(res.status_code, 200, res.json())
        self.assertEqual(res.json()["user"]["email"], "brian@example.com")
        self.assertNotIn("password", res.json()["user"])
        self.assertTrue(self.client.get("/api/auth/session/").json()["is_authenticated"])
        self.assertTrue(User.objects.get(email="brian@example.com").email_verified)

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

    def test_password_alone_does_not_sign_in(self):
        res = self.client.post("/api/auth/login/", {"email": "AMINA@example.com", "password": PASSWORD}, format="json")
        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.json()["otp_required"])
        self.assertNotIn("user", res.json())
        self.assertFalse(self.client.get("/api/auth/session/").json()["is_authenticated"])
        self.assertEqual(self.client.get("/api/accounts/profile/").status_code, 403)

    def test_password_then_code_signs_in(self):
        self.client.post("/api/auth/login/", {"email": "AMINA@example.com", "password": PASSWORD}, format="json")
        self.assertEqual(mail.outbox[-1].subject, "Your SafeDeal sign-in code")
        res = self.client.post("/api/auth/code/verify/", {"code": emailed_code()}, format="json")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["user"]["email"], "amina@example.com")
        self.assertEqual(self.client.get("/api/accounts/profile/").status_code, 200)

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
        self.client.post("/api/auth/code/verify/", {"code": emailed_code()}, format="json")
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
        self.assertEqual(res.json(), {"is_authenticated": False, "user": None, "pending_verification": None})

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
        self.client.force_login(self.user)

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


class PhoneAndRoleTests(AuthTestCase):
    """Phone is mandatory, unique and stored in E.164; role is chosen once."""

    url = "/api/auth/register/"

    def payload(self, **overrides):
        data = {
            "first_name": "Wanjiru", "last_name": "Njeri", "email": "wanjiru@example.com",
            "phone_number": "0712 345 678", "role": "seller",
            "password": PASSWORD, "password_confirm": PASSWORD,
        }
        data.update(overrides)
        return data

    def test_local_kenyan_number_is_stored_in_e164(self):
        res = self.client.post(self.url, self.payload(), format="json")
        self.assertEqual(res.status_code, 201, res.json())
        user = User.objects.get(email="wanjiru@example.com")
        self.assertEqual(user.phone_number, "+254712345678")
        self.assertEqual(user.role, "seller")
        self.assertEqual(user.get_role_display(), "Seller")

    def test_phone_is_required(self):
        for missing in ({"phone_number": ""}, {"phone_number": "   "}):
            res = self.client.post(self.url, self.payload(**missing), format="json")
            self.assertEqual(res.status_code, 400)
            self.assertIn("phone_number", res.json())
        data = self.payload()
        del data["phone_number"]
        res = self.client.post(self.url, data, format="json")
        self.assertEqual(res.status_code, 400)
        self.assertIn("phone_number", res.json())
        self.assertFalse(User.objects.exists())

    def test_invalid_numbers_are_rejected(self):
        for bad in ["12345", "+254 812 345 678", "07123", "+0712345678", "phone"]:
            res = self.client.post(self.url, self.payload(phone_number=bad), format="json")
            self.assertEqual(res.status_code, 400, bad)
            self.assertIn("phone_number", res.json())

    def test_foreign_number_with_country_code_is_accepted(self):
        res = self.client.post(self.url, self.payload(phone_number="+44 20 7946 0958"), format="json")
        self.assertEqual(res.status_code, 201, res.json())
        self.assertEqual(User.objects.get(email="wanjiru@example.com").phone_number, "+442079460958")

    def test_same_number_written_differently_is_a_duplicate(self):
        make_user(phone_number="+254712345678")
        for variant in ["0712345678", "254712345678", "+254 712-345-678"]:
            res = self.client.post(self.url, self.payload(phone_number=variant), format="json")
            self.assertEqual(res.status_code, 400, variant)
            self.assertEqual(res.json()["phone_number"], ["An account with this phone number already exists."])

    def test_role_is_required_and_must_be_known(self):
        for role in ("", "admin", "superuser"):
            res = self.client.post(self.url, self.payload(role=role), format="json")
            self.assertEqual(res.status_code, 400, role)
            self.assertIn("role", res.json())
        data = self.payload()
        del data["role"]
        self.assertEqual(self.client.post(self.url, data, format="json").status_code, 400)

    def test_role_cannot_be_changed_from_profile(self):
        user = make_user(phone_number="+254700000002", role="buyer")
        self.client.force_authenticate(user)
        res = self.client.patch("/api/accounts/profile/", {"role": "seller"}, format="json")
        self.assertEqual(res.status_code, 400)
        user.refresh_from_db()
        self.assertEqual(user.role, "buyer")

    def test_account_without_role_can_choose_once(self):
        user = make_user(phone_number="+254700000003")  # older account, role ""
        self.client.force_authenticate(user)
        res = self.client.patch("/api/accounts/profile/", {"role": "agent"}, format="json")
        self.assertEqual(res.status_code, 200, res.json())
        self.assertEqual(res.json()["role"], "agent")
        res = self.client.patch("/api/accounts/profile/", {"role": "buyer"}, format="json")
        self.assertEqual(res.status_code, 400)

    def test_profile_phone_cannot_be_blanked_or_taken(self):
        make_user(email="other@example.com", phone_number="+254711000000")
        user = make_user(phone_number="+254700000004", role="buyer")
        self.client.force_authenticate(user)
        self.assertEqual(self.client.patch("/api/accounts/profile/", {"phone_number": ""}, format="json").status_code, 400)
        res = self.client.patch("/api/accounts/profile/", {"phone_number": "0711 000 000"}, format="json")
        self.assertEqual(res.status_code, 400)
        # Saving your own number again is fine.
        res = self.client.patch("/api/accounts/profile/", {"phone_number": "0700000004"}, format="json")
        self.assertEqual(res.status_code, 200, res.json())

    def test_accounts_without_phone_do_not_clash(self):
        make_user(email="a@example.com", phone_number=None)
        make_user(email="b@example.com", phone_number=None)
        self.assertEqual(User.objects.filter(phone_number__isnull=True).count(), 2)
