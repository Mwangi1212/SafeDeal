import os
from unittest import mock

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase

User = get_user_model()
STRONG = "Correct-Horse-Battery-9"


def run(**env):
    with mock.patch.dict(os.environ, env, clear=False):
        call_command("ensure_superuser", stdout=open(os.devnull, "w"))


class EnsureSuperuserTests(TestCase):
    def setUp(self):
        patcher = mock.patch.dict(os.environ, {}, clear=False)
        patcher.start()
        self.addCleanup(patcher.stop)
        for key in ("DJANGO_SUPERUSER_EMAIL", "DJANGO_SUPERUSER_PASSWORD", "DJANGO_SUPERUSER_PROMOTE"):
            os.environ.pop(key, None)

    def test_skips_without_email(self):
        run()
        self.assertFalse(User.objects.exists())

    def test_creates_admin(self):
        run(DJANGO_SUPERUSER_EMAIL="Boss@Example.com", DJANGO_SUPERUSER_PASSWORD=STRONG)
        user = User.objects.get()
        self.assertEqual(user.email, "boss@example.com")
        self.assertTrue(user.is_superuser and user.is_staff)
        self.assertTrue(user.check_password(STRONG))

    def test_never_changes_existing_account(self):
        User.objects.create_user("boss@example.com", "old-Password-123", first_name="A", last_name="B")
        run(DJANGO_SUPERUSER_EMAIL="boss@example.com", DJANGO_SUPERUSER_PASSWORD=STRONG)
        user = User.objects.get()
        self.assertTrue(user.check_password("old-Password-123"))
        self.assertFalse(user.is_superuser)

    def test_missing_password_fails(self):
        with self.assertRaisesMessage(CommandError, "DJANGO_SUPERUSER_PASSWORD"):
            run(DJANGO_SUPERUSER_EMAIL="boss@example.com")

    def test_weak_password_fails(self):
        with self.assertRaisesMessage(CommandError, "too weak"):
            run(DJANGO_SUPERUSER_EMAIL="boss@example.com", DJANGO_SUPERUSER_PASSWORD="123")
        self.assertFalse(User.objects.exists())

    def test_promote_existing_account(self):
        User.objects.create_user("boss@example.com", "old-Password-123", first_name="A", last_name="B")
        run(DJANGO_SUPERUSER_EMAIL="boss@example.com", DJANGO_SUPERUSER_PROMOTE="true")
        user = User.objects.get()
        self.assertTrue(user.is_staff and user.is_superuser)
        self.assertTrue(user.check_password("old-Password-123"))  # password untouched
