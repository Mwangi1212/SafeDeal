"""Continue with Google. Google's token check is replaced by a fake, so these
tests run offline; verify_oauth2_token itself is Google's tested code."""
from unittest import mock

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

User = get_user_model()
CLIENT_ID = "1234567890-testclient.apps.googleusercontent.com"


def claims(**overrides):
    return {
        "iss": "https://accounts.google.com", "sub": "google-123", "email": "Amina@Gmail.com",
        "email_verified": True, "given_name": "Amina", "family_name": "Otieno", **overrides,
    }


@override_settings(GOOGLE_CLIENT_ID=CLIENT_ID)
class GoogleSignInTests(TestCase):
    def setUp(self):
        cache.clear()  # rate limits
        self.client = APIClient()
        patcher = mock.patch("apps.accounts.google.id_token.verify_oauth2_token", return_value=claims())
        self.verify = patcher.start()
        self.addCleanup(patcher.stop)

    def google(self):
        return self.client.post("/api/auth/google/", {"credential": "token"}, format="json")

    def make_user(self, **extra):
        return User.objects.create_user(
            "amina@gmail.com", "Strong-Pass-12345", first_name="Amina", last_name="Otieno",
            phone_number="+254711222333", role="buyer", **extra,
        )

    def signed_in(self):
        return self.client.get("/api/auth/session/").data["is_authenticated"]

    def test_config_exposes_client_id(self):
        self.assertEqual(self.client.get("/api/auth/google/config/").data["client_id"], CLIENT_ID)
        with override_settings(GOOGLE_CLIENT_ID=""):
            self.assertIsNone(self.client.get("/api/auth/google/config/").data["client_id"])

    def test_incomplete_client_id_hides_the_button(self):
        # A pasted ID missing its "<numbers>-" start is refused by Google.
        with override_settings(GOOGLE_CLIENT_ID="abc123.apps.googleusercontent.com"), \
                self.assertLogs("apps.accounts.google", "ERROR"):
            self.assertIsNone(self.client.get("/api/auth/google/config/").data["client_id"])

    def test_token_checked_against_our_client_id(self):
        self.google()
        self.assertEqual(self.verify.call_args.kwargs["audience"], CLIENT_ID)

    def test_existing_account_is_linked_and_signed_in_without_code(self):
        user = self.make_user()
        res = self.google()
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data["user"]["email"], "amina@gmail.com")
        self.assertTrue(self.signed_in())
        user.refresh_from_db()
        self.assertEqual(user.google_sub, "google-123")
        self.assertTrue(user.email_verified)
        self.assertFalse(user.email_codes.exists())  # no emailed code

    def test_linked_account_found_by_google_id_even_if_email_changed(self):
        self.make_user(google_sub="google-123")
        self.verify.return_value = claims(email="new.address@gmail.com")
        self.assertEqual(self.google().status_code, 200)

    def test_new_person_finishes_signup_with_role_and_phone(self):
        res = self.google()
        self.assertTrue(res.data["needs_signup"])
        self.assertEqual(res.data["profile"]["email"], "amina@gmail.com")
        self.assertFalse(self.signed_in())
        self.assertEqual(self.client.get("/api/auth/google/signup/").data["profile"]["first_name"], "Amina")

        res = self.client.post("/api/auth/google/signup/", {
            "first_name": "Amina", "last_name": "Otieno", "phone_number": "0711 222 333", "role": "seller",
        }, format="json")
        self.assertEqual(res.status_code, 201, res.data)
        self.assertTrue(self.signed_in())
        user = User.objects.get(email="amina@gmail.com")
        self.assertEqual((user.role, user.phone_number, user.google_sub), ("seller", "+254711222333", "google-123"))
        self.assertTrue(user.email_verified)
        self.assertFalse(user.has_usable_password())
        # The sign-up can't be replayed.
        self.client.logout()
        self.assertEqual(self.client.get("/api/auth/google/signup/").status_code, 400)

    def test_signup_requires_role_and_unique_phone(self):
        User.objects.create_user("other@example.com", "Strong-Pass-12345", phone_number="+254711222333", role="buyer")
        self.google()
        res = self.client.post("/api/auth/google/signup/", {
            "first_name": "Amina", "last_name": "Otieno", "phone_number": "0711222333",
        }, format="json")
        self.assertIn("role", res.data)
        self.assertIn("phone_number", res.data)

    def test_signup_without_google_step_is_refused(self):
        res = self.client.post("/api/auth/google/signup/", {
            "first_name": "A", "last_name": "B", "phone_number": "0711222333", "role": "buyer",
        }, format="json")
        self.assertEqual(res.status_code, 400)
        self.assertEqual(res.data["code"], "no_pending")

    def test_invalid_token_refused(self):
        self.verify.side_effect = ValueError("Token expired")
        res = self.google()
        self.assertEqual(res.status_code, 400)
        self.assertFalse(self.signed_in())

    def test_unverified_google_email_refused(self):
        self.verify.return_value = claims(email_verified=False)
        self.make_user()
        self.assertEqual(self.google().status_code, 400)
        self.assertFalse(self.signed_in())

    def test_wrong_issuer_refused(self):
        self.verify.return_value = claims(iss="https://evil.example")
        self.assertEqual(self.google().status_code, 400)

    def test_staff_must_use_password_and_code(self):
        self.make_user(is_staff=True)
        res = self.google()
        self.assertEqual(res.status_code, 400)
        self.assertIn("Staff", res.data["detail"])
        self.assertFalse(self.signed_in())

    def test_disabled_account_refused(self):
        self.make_user(is_active=False)
        self.assertEqual(self.google().status_code, 400)

    def test_email_linked_to_other_google_account_refused(self):
        self.make_user(google_sub="someone-else")
        self.assertEqual(self.google().status_code, 400)

    @override_settings(GOOGLE_CLIENT_ID="")
    def test_disabled_when_not_configured(self):
        self.assertEqual(self.google().status_code, 400)
        self.verify.assert_not_called()
