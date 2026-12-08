"""
Account business logic, kept out of the views so it can be reused (admin
actions, management commands, tests) and read on its own.
"""
import logging

from django.conf import settings
from django.contrib.auth import get_user_model, password_validation
from django.contrib.auth.tokens import default_token_generator
from django.core.mail import send_mail
from django.template.loader import render_to_string
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode

User = get_user_model()
logger = logging.getLogger(__name__)


class InvalidResetLink(Exception):
    """The password-reset link is malformed, expired or already used."""


def register_user(*, email, password, first_name, last_name, phone_number, role):
    """Create an account. Phone (already in E.164 form) and role are required."""
    return User.objects.create_user(
        email=email,
        password=password,
        first_name=first_name,
        last_name=last_name,
        phone_number=phone_number,
        role=role,
    )


def send_password_reset_email(email):
    """Email a reset link if an active account uses this address.

    Silently does nothing otherwise, so the API cannot be used to discover
    which email addresses have SafeDeal accounts.
    """
    user = User.objects.filter(email__iexact=email, is_active=True).first()
    if user is None or not user.has_usable_password():
        logger.info("Password reset requested for unknown or inactive email.")
        return

    uid = urlsafe_base64_encode(force_bytes(user.pk))
    token = default_token_generator.make_token(user)
    context = {
        "user": user,
        "reset_url": f"{settings.SITE_URL}/reset-password/{uid}/{token}",
        "valid_minutes": settings.PASSWORD_RESET_TIMEOUT // 60,
    }
    send_mail(
        subject="Reset your SafeDeal password",
        message=render_to_string("accounts/emails/password_reset.txt", context),
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[user.email],
    )


def reset_password(*, uid, token, new_password):
    """Set a new password from a reset link.

    The token is tied to the user's current password hash and last login, so
    it stops working as soon as it has been used once.
    """
    try:
        user = User.objects.get(pk=force_str(urlsafe_base64_decode(uid)), is_active=True)
    except (TypeError, ValueError, OverflowError, User.DoesNotExist):
        raise InvalidResetLink()

    if not default_token_generator.check_token(user, token):
        raise InvalidResetLink()

    password_validation.validate_password(new_password, user=user)  # raises DjangoValidationError
    user.set_password(new_password)
    user.save(update_fields=["password"])
    return user

