"""
Create the first admin account from environment variables, if it does not
exist yet. Runs on every start (bin/start.sh), for hosts without a shell,
such as Render's free plan.

    DJANGO_SUPERUSER_EMAIL, DJANGO_SUPERUSER_PASSWORD   (both required)
    DJANGO_SUPERUSER_FIRST_NAME, DJANGO_SUPERUSER_LAST_NAME   (optional)

It never changes an existing account's password, so a password changed
later in the app is not reset on the next deploy. Once the admin exists you
can delete DJANGO_SUPERUSER_PASSWORD from the host's variables.

If the email already belongs to an ordinary account (for example you signed
up as a buyer first), set DJANGO_SUPERUSER_PROMOTE=true: on the next start
that account becomes an admin. Its password, role and data stay the same.
"""
import os

from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "Create the admin account from DJANGO_SUPERUSER_* variables if it does not exist."

    def handle(self, *args, **options):
        email = os.environ.get("DJANGO_SUPERUSER_EMAIL", "").strip().lower()
        password = os.environ.get("DJANGO_SUPERUSER_PASSWORD", "")
        if not email:
            self.stdout.write("ensure_superuser: DJANGO_SUPERUSER_EMAIL not set, skipping.")
            return

        User = get_user_model()
        existing = User.objects.filter(email__iexact=email).first()
        if existing is not None:
            promote = os.environ.get("DJANGO_SUPERUSER_PROMOTE", "").strip().lower() in {"1", "true", "yes", "on"}
            if existing.is_staff and existing.is_superuser:
                self.stdout.write(f"ensure_superuser: {email} is already an admin.")
            elif promote:
                existing.is_staff = existing.is_superuser = True
                existing.save(update_fields=["is_staff", "is_superuser"])
                self.stdout.write(self.style.SUCCESS(f"ensure_superuser: made {email} an admin."))
            else:
                self.stdout.write(f"ensure_superuser: {email} already exists and is not an admin. "
                                  "Set DJANGO_SUPERUSER_PROMOTE=true to make it one.")
            return
        if not password:
            raise CommandError("DJANGO_SUPERUSER_EMAIL is set but DJANGO_SUPERUSER_PASSWORD is not.")

        user = User(
            email=email,
            first_name=os.environ.get("DJANGO_SUPERUSER_FIRST_NAME", "Admin"),
            last_name=os.environ.get("DJANGO_SUPERUSER_LAST_NAME", "SafeDeal"),
        )
        try:
            validate_password(password, user)
        except ValidationError as exc:
            raise CommandError("DJANGO_SUPERUSER_PASSWORD is too weak: " + " ".join(exc.messages))

        User.objects.create_superuser(
            email=email, password=password, first_name=user.first_name, last_name=user.last_name,
        )
        self.stdout.write(self.style.SUCCESS(f"ensure_superuser: created admin {email}."))
