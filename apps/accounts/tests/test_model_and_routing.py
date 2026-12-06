from django.contrib.auth import get_user_model
from django.test import TestCase


class UserModelTests(TestCase):
    def test_create_user_uses_email_and_hashes_password(self):
        user = get_user_model().objects.create_user(
            email="Buyer@Example.com", password="a-strong-pass-123", first_name="A", last_name="B"
        )
        self.assertEqual(user.email, "buyer@example.com")
        self.assertNotEqual(user.password, "a-strong-pass-123")
        self.assertTrue(user.check_password("a-strong-pass-123"))
        self.assertFalse(user.is_staff)

    def test_create_superuser(self):
        admin = get_user_model().objects.create_superuser(email="admin@example.com", password="x-strong-pass-9")
        self.assertTrue(admin.is_staff and admin.is_superuser)


class RoutingTests(TestCase):
    def test_health_endpoint(self):
        res = self.client.get("/api/health/")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["status"], "ok")

    def test_unknown_api_route_is_404_not_spa(self):
        self.assertEqual(self.client.get("/api/does-not-exist/").status_code, 404)

    def test_spa_catch_all_sets_csrf_cookie(self):
        res = self.client.get("/dashboard/buyer")
        self.assertIn(res.status_code, (200, 503))  # 503 until the frontend is built
        self.assertIn("csrftoken", res.cookies)
