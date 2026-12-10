from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.core.exceptions import ValidationError
from django.db import models

from .phone import normalize_phone


class UserManager(BaseUserManager):
    """Manager for a user model that logs in with email instead of username."""

    use_in_migrations = True

    def _create_user(self, email, password, **extra_fields):
        if not email:
            raise ValueError("An email address is required.")
        email = self.normalize_email(email).lower()
        user = self.model(email=email, **extra_fields)
        user.set_password(password)  # hashed by Django; never stored in plain text
        user.save(using=self._db)
        return user

    def create_user(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", False)
        extra_fields.setdefault("is_superuser", False)
        return self._create_user(email, password, **extra_fields)

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        if not extra_fields["is_staff"] or not extra_fields["is_superuser"]:
            raise ValueError("Superuser must have is_staff=True and is_superuser=True.")
        return self._create_user(email, password, **extra_fields)


class User(AbstractUser):
    """A SafeDeal account.

    Each account has one fixed role, chosen at sign-up. Users cannot change it
    themselves: a change goes through a request that staff review, which
    makes it harder for a scammer to switch sides of a deal.
    """

    class Role(models.TextChoices):
        # value stored in the database, label shown to people
        BUYER = "buyer", "Buyer"
        SELLER = "seller", "Seller"
        AGENT = "agent", "Agent (broker)"

    username = None
    email = models.EmailField("email address", unique=True)
    # E.164 form, e.g. +254712345678 (see phone.py). Required at sign-up and
    # unique. NULL (not "") means "no number": only accounts created before
    # phones were required, or staff made with createsuperuser, have none.
    # The database ignores NULLs when checking uniqueness, so several such
    # accounts can exist, but two accounts can never share a real number.
    phone_number = models.CharField(max_length=16, unique=True, null=True, blank=True)
    # "" = not chosen yet (accounts from before roles existed); they pick once.
    role = models.CharField(max_length=10, choices=Role.choices, blank=True, default="")
    # True once the person has typed a code we emailed them, proving the
    # address is theirs. Set by the sign-up code or by any later sign-in code.
    email_verified = models.BooleanField(default=False)
    # Google's permanent ID for this person ("sub"), once they have used
    # "Continue with Google". Empty (NULL) for password-only accounts.
    google_sub = models.CharField(max_length=255, unique=True, null=True, blank=True, editable=False)
    # The code in a seller's or agent's personal link (/pay/<code>), which
    # they share so buyers can start a protected deal with them. Created the
    # first time they open "Share my link" (apps/transactions/sharing.py).
    share_code = models.CharField(max_length=12, unique=True, null=True, blank=True, editable=False)
    # Who invited this person, if they signed up from someone's invite link
    # (/join/<code>). Used to show each user how many friends joined.
    referred_by = models.ForeignKey(
        "self", on_delete=models.SET_NULL, null=True, blank=True, related_name="referrals", editable=False,
    )

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["first_name", "last_name"]

    objects = UserManager()

    class Meta:
        ordering = ["-date_joined"]

    def __str__(self):
        return self.email

    def clean(self):
        """Runs when a form (e.g. the admin) saves a user: store phones in E.164."""
        super().clean()
        if self.phone_number:
            try:
                self.phone_number = normalize_phone(self.phone_number)
            except ValidationError as exc:
                raise ValidationError({"phone_number": exc.messages})
        else:
            self.phone_number = None


class EmailCode(models.Model):
    """A one-time 6-digit code we emailed to a user.

    The code itself is never stored: only an HMAC "fingerprint" of it (see
    otp.py), so a copy of the database does not reveal any working code.
    A code is spent when it is used, replaced, expired or guessed wrong too
    many times.
    """

    class Purpose(models.TextChoices):
        VERIFY_EMAIL = "verify_email", "Verify email address"
        LOGIN = "login", "Sign in"

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="email_codes")
    purpose = models.CharField(max_length=20, choices=Purpose.choices)
    code_hash = models.CharField(max_length=64)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    attempts = models.PositiveSmallIntegerField(default=0)  # wrong guesses so far
    used_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["user", "purpose", "-created_at"])]

    def __str__(self):
        return f"{self.get_purpose_display()} code for {self.user} ({self.created_at:%Y-%m-%d %H:%M})"
