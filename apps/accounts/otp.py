"""
Emailed one-time codes: email verification at sign-up and a second step at
every sign-in (two-factor authentication).

How a sign-in works
-------------------
1. The password is checked (views.LoginView). On success the user is NOT
   signed in. Instead the session remembers "this browser passed the
   password step for user X" (start_pending) and a code is emailed.
2. The user types the code (views.VerifyCodeView). Only if it matches does
   Django's login() run. Every protected endpoint checks that real login,
   so the password alone opens nothing.

How the codes are protected
---------------------------
* Random 6 digits from `secrets` (made for security, unlike `random`).
* Stored as an HMAC fingerprint keyed with SECRET_KEY, never as the code
  itself, so a leaked database copy reveals no working code.
* Compared in constant time, so response timing leaks nothing.
* 5-minute lifetime, single use; a new code cancels the previous one.
* 5 wrong guesses kill a code; 3 killed codes in 15 minutes lock the
  account's codes for 15 minutes; 60 s between sends; 6 sends an hour.
"""
import logging
import secrets
from dataclasses import dataclass
from datetime import timedelta

from django.conf import settings
from django.core.mail import send_mail
from django.db.models import F
from django.template.loader import render_to_string
from django.utils import timezone
from django.utils.crypto import constant_time_compare, salted_hmac

from .models import EmailCode, User

logger = logging.getLogger(__name__)

PENDING_SESSION_KEY = "sd_pending_auth"
Purpose = EmailCode.Purpose


# ---------------------------------------------------------------------------
# Errors the views turn into friendly messages
# ---------------------------------------------------------------------------
class CodeError(Exception):
    """Base class. `message` is safe to show to the user."""

    message = "That code did not work."

    def __init__(self, message=None, retry_after=None):
        super().__init__(message or self.message)
        self.message = message or self.message
        self.retry_after = retry_after  # seconds, when waiting will help


class WrongCode(CodeError):
    pass


class CodeExpired(CodeError):
    message = "This code has expired or has already been used. Request a new one."


class ResendTooSoon(CodeError):
    message = "Please wait a moment before requesting another code."


class TooManyRequests(CodeError):
    message = "Too many codes requested. Please try again later."


class Locked(CodeError):
    message = "Too many wrong codes. For your security, please wait 15 minutes and try again."


class EmailNotSent(CodeError):
    message = "We could not send the email just now. Please try again in a few minutes."


# ---------------------------------------------------------------------------
# Hashing
# ---------------------------------------------------------------------------
def _fingerprint(user, purpose, code):
    # The user and purpose are part of the input, so a code for one account or
    # purpose can never match another's, even if the digits are the same.
    return salted_hmac(
        "safedeal.accounts.email-code", f"{user.pk}:{purpose}:{code}", algorithm="sha256"
    ).hexdigest()


# ---------------------------------------------------------------------------
# Limits
# ---------------------------------------------------------------------------
def lock_remaining(user):
    """Seconds until the account may use codes again (0 = not locked)."""
    now = timezone.now()
    window_start = now - timedelta(seconds=settings.OTP_LOCKOUT_SECONDS)
    killed = list(
        EmailCode.objects.filter(
            user=user, created_at__gte=window_start, attempts__gte=settings.OTP_MAX_ATTEMPTS,
        ).values_list("created_at", flat=True)
    )
    if len(killed) < settings.OTP_LOCKOUT_FAILED_CODES:
        return 0
    unlock_at = max(killed) + timedelta(seconds=settings.OTP_LOCKOUT_SECONDS)
    return max(0, int((unlock_at - now).total_seconds()))


def _latest(user, purpose):
    return EmailCode.objects.filter(user=user, purpose=purpose).order_by("-created_at").first()


def _usable(code):
    return (
        code is not None
        and code.used_at is None
        and code.expires_at > timezone.now()
        and code.attempts < settings.OTP_MAX_ATTEMPTS
    )


def resend_wait(user, purpose):
    """Seconds before another code may be sent (0 = now)."""
    latest = _latest(user, purpose)
    if latest is None:
        return 0
    ready_at = latest.created_at + timedelta(seconds=settings.OTP_RESEND_COOLDOWN_SECONDS)
    return max(0, int((ready_at - timezone.now()).total_seconds()))


# ---------------------------------------------------------------------------
# Issue and check
# ---------------------------------------------------------------------------
EMAILS = {
    Purpose.VERIFY_EMAIL: {
        "subject": "Your SafeDeal verification code",
        "intro": "Welcome to SafeDeal! Enter this code to confirm your email address:",
        "not_you": "If you did not create a SafeDeal account, you can ignore this email.",
    },
    Purpose.LOGIN: {
        "subject": "Your SafeDeal sign-in code",
        "intro": "Someone (hopefully you) just entered your password. Enter this code to finish signing in:",
        "not_you": (
            "If this was not you, someone knows your password. Change it now from "
            "\"Forgot your password?\" on the login page. Without this code they cannot get in."
        ),
    },
}


def issue_code(user, purpose, *, reuse_recent=False):
    """Create a code and email it. Returns the EmailCode row.

    reuse_recent: used right after a correct password. If a still-valid
    code exists, keep it (someone pressing "Log in" twice). If not (e.g. they
    signed in and out a moment ago), send a fresh one without the resend
    wait: a correct password is a good reason. The hourly cap and lockout
    still apply.
    """
    if lock_remaining(user):
        raise Locked(retry_after=lock_remaining(user))

    latest = _latest(user, purpose)
    wait = resend_wait(user, purpose)
    if reuse_recent and _usable(latest):
        return latest
    if wait and not reuse_recent:
        raise ResendTooSoon(retry_after=wait)

    hour_ago = timezone.now() - timedelta(hours=1)
    if EmailCode.objects.filter(user=user, created_at__gte=hour_ago).count() >= settings.OTP_MAX_CODES_PER_HOUR:
        raise TooManyRequests()

    # Only the newest code works: retire any older unused ones.
    now = timezone.now()
    EmailCode.objects.filter(user=user, purpose=purpose, used_at__isnull=True, expires_at__gt=now).update(expires_at=now)

    code = f"{secrets.randbelow(10**6):06d}"
    row = EmailCode.objects.create(
        user=user,
        purpose=purpose,
        code_hash=_fingerprint(user, purpose, code),
        expires_at=now + timedelta(seconds=settings.OTP_CODE_TTL_SECONDS),
    )

    text = EMAILS[purpose]
    body = render_to_string("accounts/emails/code.txt", {
        "user": user,
        "code": code,
        "intro": text["intro"],
        "not_you": text["not_you"],
        "valid_minutes": settings.OTP_CODE_TTL_SECONDS // 60,
    })
    try:
        send_mail(text["subject"], body, settings.DEFAULT_FROM_EMAIL, [user.email], fail_silently=False)
    except Exception:  # SMTP down, wrong password, provider refused…
        # Never pretend it was sent. The caller rolls the request back.
        logger.exception("Could not send %s code email to user %s", purpose, user.pk)
        raise EmailNotSent()
    if "console" in settings.EMAIL_BACKEND:
        # Email is not connected (e.g. a fresh Render deploy): the code is only
        # in the logs. One searchable line, on the same stream as the server's
        # own messages. Never happens once a real email backend is set.
        logger.warning("EMAIL NOT CONNECTED: SafeDeal %s code for %s is %s", purpose, user.email, code)
    return row


def check_code(user, purpose, code):
    """Accept the code (marking it used) or raise a CodeError."""
    remaining_lock = lock_remaining(user)
    if remaining_lock:
        raise Locked(retry_after=remaining_lock)

    # select_for_update locks the row, so two guesses sent at the same moment
    # cannot both be counted as the "first" wrong attempt.
    latest = (
        EmailCode.objects.select_for_update()
        .filter(user=user, purpose=purpose)
        .order_by("-created_at")
        .first()
    )
    if not _usable(latest):
        raise CodeExpired()

    entered = "".join(ch for ch in str(code) if ch.isdigit())
    if len(entered) != 6 or not constant_time_compare(latest.code_hash, _fingerprint(user, purpose, entered)):
        EmailCode.objects.filter(pk=latest.pk).update(attempts=F("attempts") + 1)
        left = settings.OTP_MAX_ATTEMPTS - (latest.attempts + 1)
        if left <= 0:
            if lock_remaining(user):
                raise Locked(retry_after=lock_remaining(user))
            raise CodeExpired("Too many wrong attempts for this code. Request a new one.")
        raise WrongCode(f"That code is not right. {left} attempt{'s' if left != 1 else ''} left.")

    latest.used_at = timezone.now()
    latest.save(update_fields=["used_at"])
    if not user.email_verified:  # typing a code we emailed proves the address
        user.email_verified = True
        user.save(update_fields=["email_verified"])
        from apps.transactions.services import link_seller_invitations

        link_seller_invitations(user)  # deals a buyer sent to this email before they joined


# ---------------------------------------------------------------------------
# "Halfway signed in" state, kept in the server-side session
# ---------------------------------------------------------------------------
@dataclass
class Pending:
    user: User
    purpose: str


def start_pending(request, user, purpose):
    request.session[PENDING_SESSION_KEY] = {
        "user_id": user.pk,
        "purpose": purpose,
        "started": int(timezone.now().timestamp()),
    }


def get_pending(request):
    data = request.session.get(PENDING_SESSION_KEY)
    if not data:
        return None
    too_old = timezone.now().timestamp() - data.get("started", 0) > settings.OTP_PENDING_SECONDS
    user = User.objects.filter(pk=data.get("user_id"), is_active=True).first()
    if too_old or user is None:
        clear_pending(request)
        return None
    return Pending(user=user, purpose=data["purpose"])


def clear_pending(request):
    request.session.pop(PENDING_SESSION_KEY, None)


def mask_email(email):
    """amina@example.com -> a•••@example.com: enough to recognise the inbox,
    without revealing the address (not even its length)."""
    local, _, domain = email.partition("@")
    return f"{local[:1]}•••@{domain}"


def describe_pending(pending):
    """What the verification page needs to know. Contains no secrets."""
    latest = _latest(pending.user, pending.purpose)
    expires_in = 0
    if _usable(latest):
        expires_in = max(0, int((latest.expires_at - timezone.now()).total_seconds()))
    return {
        "purpose": pending.purpose,
        "email": mask_email(pending.user.email),
        "expires_in": expires_in,
        "resend_in": resend_wait(pending.user, pending.purpose),
        # Honest about delivery: in development emails go to the terminal.
        "email_delivery": "console" if "console" in settings.EMAIL_BACKEND else "email",
    }
