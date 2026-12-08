"""Emailed one-time codes: the rules in apps/accounts/otp.py, end to end."""
from datetime import timedelta
from unittest import mock

from django.core import mail
from django.test import override_settings
from django.utils import timezone
from rest_framework.throttling import ScopedRateThrottle

from apps.accounts.models import EmailCode

from .test_auth_api import PASSWORD, AuthTestCase, emailed_code, make_user

LOGIN = "/api/auth/login/"
VERIFY = "/api/auth/code/verify/"
RESEND = "/api/auth/code/resend/"


class EmailCodeTests(AuthTestCase):
    def setUp(self):
        super().setUp()
        self.user = make_user(phone_number="+254700000010", role="buyer")

    def start_login(self):
        res = self.client.post(LOGIN, {"email": "amina@example.com", "password": PASSWORD}, format="json")
        self.assertEqual(res.status_code, 200, res.json())
        return emailed_code()

    def verify(self, code):
        return self.client.post(VERIFY, {"code": code}, format="json")

    def signed_in(self):
        return self.client.get("/api/auth/session/").json()["is_authenticated"]

    def wrong(self, code):
        return "000000" if code != "000000" else "111111"

    # --- storage -----------------------------------------------------------
    def test_code_is_not_stored_in_plain_text(self):
        code = self.start_login()
        row = EmailCode.objects.get(user=self.user)
        self.assertNotIn(code, row.code_hash)
        self.assertEqual(len(row.code_hash), 64)

    def test_code_only_reaches_the_account_email(self):
        self.start_login()
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["amina@example.com"])

    # --- correct use ---------------------------------------------------------
    def test_code_with_spaces_is_accepted(self):
        code = self.start_login()
        self.assertEqual(self.verify(f"{code[:3]} {code[3:]}").status_code, 200)
        self.assertTrue(self.signed_in())

    def test_code_works_only_once(self):
        code = self.start_login()
        self.assertEqual(self.verify(code).status_code, 200)
        self.client.post("/api/auth/logout/")
        # Same browser, password step again, but replaying the old code fails.
        self.client.post(LOGIN, {"email": "amina@example.com", "password": PASSWORD}, format="json")
        self.assertEqual(self.verify(code).status_code, 400)
        self.assertFalse(self.signed_in())

    def test_verify_without_password_step_is_refused(self):
        self.start_login()
        other = self.client_class()
        res = other.post(VERIFY, {"code": emailed_code()}, format="json")
        self.assertEqual(res.status_code, 400)
        self.assertEqual(res.json()["code"], "no_pending")

    # --- wrong codes and lockout --------------------------------------------
    def test_wrong_code_counts_down_then_dies(self):
        code = self.start_login()
        for left in (4, 3, 2, 1):
            res = self.verify(self.wrong(code))
            self.assertEqual(res.status_code, 400)
            self.assertIn(f"{left} attempt", res.json()["detail"])
        res = self.verify(self.wrong(code))
        self.assertIn("Request a new one", res.json()["detail"])
        # Even the right code is useless now.
        self.assertEqual(self.verify(code).status_code, 400)
        self.assertFalse(self.signed_in())

    @override_settings(OTP_RESEND_COOLDOWN_SECONDS=0)
    # The per-IP limit (10/min) would stop this test first; lift it so the
    # per-account lock behind it is what gets tested.
    @mock.patch.dict(ScopedRateThrottle.THROTTLE_RATES, {"otp": "100/min"})
    def test_three_dead_codes_lock_the_account(self):
        code = self.start_login()
        for round_ in range(3):
            for _ in range(5):
                res = self.verify(self.wrong(code))
            if round_ < 2:
                self.assertEqual(self.client.post(RESEND).status_code, 200)
                code = emailed_code()
        self.assertEqual(res.status_code, 429)
        self.assertIn("15 minutes", res.json()["detail"])
        # Locked: logging in again is refused before any email is sent.
        sent = len(mail.outbox)
        res = self.client.post(LOGIN, {"email": "amina@example.com", "password": PASSWORD}, format="json")
        self.assertEqual(res.status_code, 429)
        self.assertEqual(len(mail.outbox), sent)

    def test_code_expires_after_five_minutes(self):
        code = self.start_login()
        later = timezone.now() + timedelta(minutes=5, seconds=1)
        with mock.patch("django.utils.timezone.now", return_value=later):
            res = self.verify(code)
        self.assertEqual(res.status_code, 400)
        self.assertIn("expired", res.json()["detail"])

    # --- resending -----------------------------------------------------------
    def test_resend_needs_a_short_wait_and_replaces_the_old_code(self):
        first = self.start_login()
        res = self.client.post(RESEND)
        self.assertEqual(res.status_code, 429)
        self.assertGreater(res.json()["retry_after"], 0)

        later = timezone.now() + timedelta(seconds=61)
        with mock.patch("django.utils.timezone.now", return_value=later):
            self.assertEqual(self.client.post(RESEND).status_code, 200)
            second = emailed_code()
            if second != first:
                self.assertEqual(self.verify(first).status_code, 400)  # old one retired
            self.assertEqual(self.verify(second).status_code, 200)

    def test_signing_in_again_soon_after_gets_a_fresh_code(self):
        self.assertEqual(self.verify(self.start_login()).status_code, 200)
        self.client.post("/api/auth/logout/")
        second = self.start_login()  # within the 60 s resend wait
        self.assertEqual(len(mail.outbox), 2)
        self.assertGreater(self.client.get("/api/auth/session/").json()["pending_verification"]["expires_in"], 0)
        self.assertEqual(self.verify(second).status_code, 200)

    def test_pressing_log_in_twice_reuses_the_code(self):
        code = self.start_login()
        self.client.post(LOGIN, {"email": "amina@example.com", "password": PASSWORD}, format="json")
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(self.verify(code).status_code, 200)

    # --- email failures --------------------------------------------------------
    def test_failed_email_is_reported_and_signup_undone(self):
        payload = {
            "first_name": "Juma", "last_name": "Ali", "email": "juma@example.com",
            "phone_number": "0711222333", "role": "agent",
            "password": PASSWORD, "password_confirm": PASSWORD,
        }
        with mock.patch("apps.accounts.otp.send_mail", side_effect=OSError("SMTP down")):
            res = self.client.post("/api/auth/register/", payload, format="json")
        self.assertEqual(res.status_code, 503)
        self.assertIn("could not send", res.json()["detail"])
        self.assertFalse(self.user.__class__.objects.filter(email="juma@example.com").exists())


class ThrottleTests(AuthTestCase):
    def test_code_guessing_is_rate_limited_per_ip(self):
        make_user(phone_number="+254700000011")
        self.client.post(LOGIN, {"email": "amina@example.com", "password": PASSWORD}, format="json")
        codes = [self.client.post(VERIFY, {"code": "000000"}, format="json").status_code for _ in range(11)]
        self.assertEqual(codes[-1], 429)


class AdminLoginTests(AuthTestCase):
    def test_admin_login_form_redirects_to_two_step_login(self):
        res = self.client.get("/admin/login/?next=/admin/accounts/user/")
        self.assertEqual(res.status_code, 302)
        self.assertEqual(res["Location"], "/login?next=%2Fadmin%2Faccounts%2Fuser%2F")

    def test_admin_password_post_cannot_sign_in(self):
        make_user(email="boss@example.com", is_staff=True, is_superuser=True)
        self.client.post("/admin/login/", {"username": "boss@example.com", "password": PASSWORD})
        self.assertEqual(self.client.get("/admin/").status_code, 302)  # still sent to login

    def test_next_cannot_point_to_another_site(self):
        res = self.client.get("/admin/login/?next=https://evil.example/")
        self.assertEqual(res["Location"], "/login?next=%2Fadmin%2F")
