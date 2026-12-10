"""
"Continue with Google".

How it works
------------
1. The React page shows Google's own button (Google Identity Services).
   When the person picks their Google account, Google hands the page a
   signed "ID token" (a JWT) saying who they are.
2. The page sends that token to /api/auth/google/. verify_token() checks
   Google's signature, that the token was made for OUR client ID, that it
   has not expired, and that Google has verified the email address. A token
   that fails any check is refused: the browser is never trusted on its own.
3. Then:
   * someone already linked to this Google account is signed in;
   * an existing SafeDeal account with the same (Google-verified) email is
     linked to Google and signed in;
   * anyone else is new: we keep their Google details in the session for a
     few minutes and ask for the two things Google doesn't give us, their
     role and phone number, before creating the account.

Signing in with Google skips the emailed 6-digit code: Google has already
checked the person. Staff accounts are the exception: they must use
password + code, because a staff session also opens the Django admin.

Setting it up (Google Cloud console -> APIs & Services -> Credentials):
an OAuth client of type "Web application" whose "Authorized JavaScript
origins" list every address the site is opened from, e.g.
http://localhost:5173, http://localhost and https://<your-app>.onrender.com.
Its client ID goes in GOOGLE_CLIENT_ID.
"""
import logging
import re
import time
from dataclasses import asdict, dataclass

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token

logger = logging.getLogger(__name__)
User = get_user_model()

SESSION_KEY = "google_signup"
SIGNUP_MINUTES = 15
GOOGLE_ISSUERS = {"accounts.google.com", "https://accounts.google.com"}


class GoogleAuthError(Exception):
    """Sign-in refused. The message is safe to show to the user."""


@dataclass
class GoogleProfile:
    sub: str  # Google's permanent ID for the person (emails can change; this can't)
    email: str
    first_name: str
    last_name: str


# Every Google OAuth client ID has this shape.
CLIENT_ID_SHAPE = re.compile(r"^\d+-[a-z0-9]+\.apps\.googleusercontent\.com$")


def is_enabled():
    """True when a complete client ID is configured. A malformed one (for
    example missing the number at the front after a bad copy-paste) would
    show a button that Google then refuses, so it is treated as not set."""
    client_id = settings.GOOGLE_CLIENT_ID
    if not client_id:
        return False
    if not CLIENT_ID_SHAPE.match(client_id):
        logger.error(
            "GOOGLE_CLIENT_ID is not a complete Google client ID (expected "
            "'<numbers>-<letters>.apps.googleusercontent.com'). The Google button is hidden."
        )
        return False
    return True


def verify_token(credential):
    """Check a Google ID token and return who it belongs to."""
    if not is_enabled():
        raise GoogleAuthError("Signing in with Google is not available.")
    if not credential or not isinstance(credential, str):
        raise GoogleAuthError("Google did not send a sign-in token. Please try again.")
    try:
        claims = id_token.verify_oauth2_token(
            credential, google_requests.Request(), audience=settings.GOOGLE_CLIENT_ID,
        )
    except ValueError:
        # Bad signature, wrong audience, expired, malformed...
        logger.info("Rejected a Google sign-in token.")
        raise GoogleAuthError("We couldn't confirm your Google sign-in. Please try again.") from None
    except Exception:  # network trouble fetching Google's public keys
        logger.exception("Could not verify a Google sign-in token.")
        raise GoogleAuthError("Google sign-in is unavailable right now. Please try again shortly.") from None

    if claims.get("iss") not in GOOGLE_ISSUERS:
        raise GoogleAuthError("We couldn't confirm your Google sign-in. Please try again.")
    if not claims.get("email") or not claims.get("email_verified"):
        raise GoogleAuthError("Your Google account's email address isn't verified by Google.")
    return GoogleProfile(
        sub=str(claims["sub"]),
        email=claims["email"].strip().lower(),
        first_name=(claims.get("given_name") or "").strip()[:150],
        last_name=(claims.get("family_name") or "").strip()[:150],
    )


def _usable(user):
    if not user.is_active:
        raise GoogleAuthError("This account is disabled. Contact SafeDeal support.")
    if user.is_staff:
        raise GoogleAuthError("Staff accounts must sign in with their password and emailed code.")
    return user


def find_or_link(profile):
    """The account for this Google identity, linking it by email if needed.
    Returns None when the person has no SafeDeal account yet."""
    user = User.objects.filter(google_sub=profile.sub).first()
    if user:
        return _usable(user)

    user = User.objects.filter(email__iexact=profile.email).first()
    if user is None:
        return None
    _usable(user)
    if user.google_sub and user.google_sub != profile.sub:
        raise GoogleAuthError("This email is already linked to a different Google account.")
    # Google has verified the address, so it also proves the email is theirs.
    user.google_sub = profile.sub
    user.email_verified = True
    user.save(update_fields=["google_sub", "email_verified"])
    logger.info("Linked a Google account to user %s.", user.pk)
    from apps.transactions.services import link_seller_invitations

    link_seller_invitations(user)
    return user


# --- New people: finish sign-up --------------------------------------------

def start_signup(request, profile):
    request.session[SESSION_KEY] = {**asdict(profile), "expires": time.time() + SIGNUP_MINUTES * 60}


def get_signup(request):
    data = request.session.get(SESSION_KEY)
    if not data or data.get("expires", 0) < time.time():
        clear_signup(request)
        return None
    return GoogleProfile(**{k: data[k] for k in ("sub", "email", "first_name", "last_name")})


def clear_signup(request):
    request.session.pop(SESSION_KEY, None)


def create_account(profile, *, first_name, last_name, phone_number, role):
    """Create the account for a new Google user. It has no password: they
    always sign in with Google."""
    if User.objects.filter(email__iexact=profile.email).exists() or \
            User.objects.filter(google_sub=profile.sub).exists():
        raise GoogleAuthError("An account already exists for this Google account. Please sign in instead.")
    try:
        with transaction.atomic():
            user = User.objects.create_user(
                email=profile.email,
                password=None,  # unusable password
                first_name=first_name,
                last_name=last_name,
                phone_number=phone_number,
                role=role,
                email_verified=True,
            )
            user.google_sub = profile.sub
            user.save(update_fields=["google_sub"])
    except IntegrityError:
        # Two tabs finishing at once, or the phone was taken a moment ago.
        raise GoogleAuthError("This account or phone number was just registered. Please sign in instead.") from None
    from apps.transactions.services import link_seller_invitations

    link_seller_invitations(user)  # deals a buyer sent to this email before they joined
    return user
