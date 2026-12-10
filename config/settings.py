"""
SafeDeal settings.

SafeDeal is a monolith: one Django project serves the REST API (/api/),
the admin (/admin/) and the built React single-page app (everything else).
Secrets and environment-specific values come from environment variables
(loaded from a local .env file in development).
"""
import os
from pathlib import Path

import dj_database_url
from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def env(name, default=None, required=False):
    # A variable set to "" (e.g. left blank in a hosting dashboard) counts as unset.
    value = os.environ.get(name) or default
    if required and not value:
        raise ImproperlyConfigured(f"Environment variable {name} is required.")
    return value


def env_clean(name, default=""):
    """Like env(), for values pasted from a provider's portal: drops spaces,
    line breaks and quotes copied along with the value."""
    return str(env(name, default)).strip().strip("'\"").strip()


def env_bool(name, default=False):
    return str(env(name, default)).lower() in {"1", "true", "yes", "on"}


SECRET_KEY = env("DJANGO_SECRET_KEY", required=True)
DEBUG = env_bool("DJANGO_DEBUG", False)
ALLOWED_HOSTS = [h.strip() for h in env("DJANGO_ALLOWED_HOSTS", "").split(",") if h.strip()]
# Render exposes the service's public hostname; trust it automatically.
if os.environ.get("RENDER_EXTERNAL_HOSTNAME"):
    ALLOWED_HOSTS.append(os.environ["RENDER_EXTERNAL_HOSTNAME"])

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # Third party
    "rest_framework",
    # SafeDeal domain apps
    "apps.accounts",
    "apps.transactions",
    "apps.payments",
    "apps.wallet",
    "apps.shipments",
    "apps.disputes",
    "apps.notifications",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    # Serves collected static files (incl. the React build) efficiently in production.
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

# The React build output. `npm run build` in frontend/ writes here.
FRONTEND_DIST = BASE_DIR / "frontend" / "dist"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates", FRONTEND_DIST],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

# ---------------------------------------------------------------------------
# Database — PostgreSQL is the target. In production, hosting platforms
# (Render) provide a single DATABASE_URL, which takes precedence.
# SQLite is allowed only as a temporary local fallback (DB_ENGINE=sqlite).
# ---------------------------------------------------------------------------
DB_ENGINE = env("DB_ENGINE", "postgresql")
if env("DATABASE_URL"):
    DATABASES = {
        "default": dj_database_url.parse(
            env("DATABASE_URL"),
            conn_max_age=600,
            conn_health_checks=True,
        )
    }
elif DB_ENGINE == "sqlite":
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
        }
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": env("DB_NAME", required=True),
            "USER": env("DB_USER", required=True),
            "PASSWORD": env("DB_PASSWORD", required=True),
            "HOST": env("DB_HOST", "localhost"),
            "PORT": env("DB_PORT", "5432"),
        }
    }
# Every request runs in a DB transaction; an exception rolls the whole request back.
DATABASES["default"]["ATOMIC_REQUESTS"] = True

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Custom user model — must exist before the first migration.
AUTH_USER_MODEL = "accounts.User"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 10}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = "Africa/Nairobi"
USE_I18N = True
USE_TZ = True

# ---------------------------------------------------------------------------
# Static & media files
# ---------------------------------------------------------------------------
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
# Vite builds with base "/static/", so its assets live in dist/ and are
# collected/served as ordinary Django static files.
STATICFILES_DIRS = [d for d in [BASE_DIR / "static", FRONTEND_DIST] if d.exists()]

STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {
        # Compressed, cache-busted file names; long-lived browser caching.
        "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage",
    },
}

MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"

# ---------------------------------------------------------------------------
# Transactions (apps/transactions). Changing these affects new deals only;
# each deal stores the values it was created with.
# ---------------------------------------------------------------------------
from decimal import Decimal  # noqa: E402

# SafeDeal's fee, always paid by the buyer on top of the price. Change it here
# (or with the environment variable); the frontend reads it from the API.
TRANSACTION_FEE_PERCENT = Decimal(env("TRANSACTION_FEE_PERCENT", "0.5"))
TRANSACTION_MIN_AMOUNT = Decimal(env("TRANSACTION_MIN_AMOUNT", "10"))        # KES
TRANSACTION_MAX_AMOUNT = Decimal(env("TRANSACTION_MAX_AMOUNT", "1000000"))    # KES
# How long an invitation (link and email) stays valid before the deal expires.
TRANSACTION_ACCEPT_HOURS = int(env("TRANSACTION_ACCEPT_HOURS", "72"))
TRANSACTION_PAY_HOURS = int(env("TRANSACTION_PAY_HOURS", "48"))         # after acceptance
TRANSACTION_DISPATCH_DAYS_MIN = 1
TRANSACTION_DISPATCH_DAYS_MAX = 14
# After delivery, the buyer has this long to inspect the item and either
# confirm or open a dispute. If they do neither, the seller is paid.
TRANSACTION_INSPECTION_HOURS = int(env("TRANSACTION_INSPECTION_HOURS", "48"))

# ---------------------------------------------------------------------------
# Payments: M-Pesa Daraja API (apps/payments). See README "M-Pesa payments".
# With no consumer key set, payments run in simulated test mode: nothing is
# sent to Safaricom and the deal page offers "approve / decline" buttons in
# place of the PIN prompt.
# ---------------------------------------------------------------------------
MPESA_ENV = env_clean("MPESA_ENV", "sandbox").lower()
if MPESA_ENV not in {"sandbox", "production"}:
    raise ImproperlyConfigured('MPESA_ENV must be "sandbox" or "production".')
MPESA_CONSUMER_KEY = env_clean("MPESA_CONSUMER_KEY")
MPESA_CONSUMER_SECRET = env_clean("MPESA_CONSUMER_SECRET")
# The paybill or till number that receives buyers' payments, and its
# Lipa na M-Pesa Online passkey. Sandbox values are on the Daraja portal.
MPESA_SHORTCODE = env_clean("MPESA_SHORTCODE", "174379")
MPESA_PASSKEY = env_clean("MPESA_PASSKEY")
# "CustomerPayBillOnline" for a paybill, "CustomerBuyGoodsOnline" for a till.
MPESA_TRANSACTION_TYPE = env_clean("MPESA_TRANSACTION_TYPE", "CustomerPayBillOnline")
# Payouts (B2C). Without these, payouts are queued for staff to send by hand
# and record in the admin.
MPESA_B2C_SHORTCODE = env_clean("MPESA_B2C_SHORTCODE")
MPESA_B2C_INITIATOR = env_clean("MPESA_B2C_INITIATOR")
MPESA_B2C_SECURITY_CREDENTIAL = env_clean("MPESA_B2C_SECURITY_CREDENTIAL")
# Reversals send a payment back to the number it came from. The initiator is
# an API user of the paybill/till that received it (MPESA_SHORTCODE) with the
# "Org Reversals Initiator" role. Default: the B2C values (on the sandbox the
# same "testapi" user does both). Without them, staff reverse on the M-Pesa
# portal and record the receipt in the admin.
MPESA_REVERSAL_INITIATOR = env_clean("MPESA_REVERSAL_INITIATOR") or MPESA_B2C_INITIATOR
MPESA_REVERSAL_SECURITY_CREDENTIAL = (env_clean("MPESA_REVERSAL_SECURITY_CREDENTIAL")
                                      or MPESA_B2C_SECURITY_CREDENTIAL)
# Safaricom calls these URLs with results, so they must be public HTTPS
# addresses. Defaults to SITE_URL (set below). The secret is part of the
# path, so only Safaricom (who we give the URL to) can reach the endpoint.
MPESA_CALLBACK_BASE_URL = env_clean("MPESA_CALLBACK_BASE_URL")
MPESA_CALLBACK_SECRET = env_clean("MPESA_CALLBACK_SECRET")

# ---------------------------------------------------------------------------
# Django REST Framework
# Session auth: the SPA is served from the same origin as the API, so the
# browser's session cookie authenticates requests and Django's CSRF
# protection applies. No tokens are stored in JavaScript.
# ---------------------------------------------------------------------------
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.SessionAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 20,
    # Rate limits for sensitive endpoints, applied per client IP / user.
    # Slows down password guessing and reset-email spam.
    "DEFAULT_THROTTLE_RATES": {
        "auth": "10/min",
        "password_reset": "5/hour",
        # Entering / resending emailed codes, per client IP. The per-code and
        # per-account limits in apps/accounts/otp.py apply on top of this.
        "otp": "10/min",
    },
}

# ---------------------------------------------------------------------------
# Accounts & email
# ---------------------------------------------------------------------------
# Public address of the app. Used to build links in emails (password reset)
# instead of trusting the request's Host header, which an attacker can forge.
# On Render, RENDER_EXTERNAL_URL (https://<service>.onrender.com) is the fallback.
SITE_URL = env("SITE_URL", env("RENDER_EXTERNAL_URL", "http://localhost:5173")).rstrip("/")
MPESA_CALLBACK_BASE_URL = (MPESA_CALLBACK_BASE_URL or SITE_URL).rstrip("/")
# Derived from SECRET_KEY when not set, so it is stable but never guessable.
if not MPESA_CALLBACK_SECRET:
    import hashlib  # noqa: E402

    MPESA_CALLBACK_SECRET = hashlib.sha256(f"mpesa-callback:{SECRET_KEY}".encode()).hexdigest()[:32]

# Django's CSRF check compares the browser's Origin header with the host.
# In development the page is served by Vite (localhost:5173) and proxied to
# Django (localhost:8000), so the app's own origin must be trusted explicitly.
# Only SITE_URL (plus any extra origins you list) is trusted — never "*".
CSRF_TRUSTED_ORIGINS = [SITE_URL] + [
    o.strip() for o in env("DJANGO_CSRF_TRUSTED_ORIGINS", "").split(",") if o.strip()
]
# "localhost" and "127.0.0.1" are the same machine, but browsers treat them as
# different origins. In development, trust both spellings so the app works
# whichever address is typed. (Production uses a real domain, so this is skipped.)
if DEBUG and "//localhost" in SITE_URL:
    CSRF_TRUSTED_ORIGINS.append(SITE_URL.replace("//localhost", "//127.0.0.1"))

# Password-reset links expire after one hour.
PASSWORD_RESET_TIMEOUT = 60 * 60

# Emailed one-time codes (sign-up verification and every sign-in).
OTP_CODE_TTL_SECONDS = 5 * 60          # a code works for 5 minutes…
OTP_MAX_ATTEMPTS = 5                   # …and dies after 5 wrong guesses
OTP_RESEND_COOLDOWN_SECONDS = 60       # wait this long before asking for another
OTP_MAX_CODES_PER_HOUR = 6             # stops email-bombing an inbox
OTP_LOCKOUT_FAILED_CODES = 3           # this many codes killed by wrong guesses…
OTP_LOCKOUT_SECONDS = 15 * 60          # …within 15 minutes locks codes for 15 minutes
OTP_PENDING_SECONDS = 15 * 60          # time to finish after the password / sign-up step

# Development prints emails to the runserver console. Production sends via
# the Gmail API (HTTPS; works where hosts block SMTP) with
# EMAIL_BACKEND=apps.notifications.email_backends.GmailAPIBackend and the
# GMAIL_* variables below. SMTP via the EMAIL_* variables also still works.
EMAIL_BACKEND = env("EMAIL_BACKEND", "django.core.mail.backends.console.EmailBackend")
EMAIL_HOST = env("EMAIL_HOST", "")
EMAIL_PORT = int(env("EMAIL_PORT", "587"))
EMAIL_HOST_USER = env("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = env("EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = env_bool("EMAIL_USE_TLS", True)
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", "SafeDeal <no-reply@safedeal.example>")
# Give up on an unresponsive mail server after 10 seconds instead of hanging
# the request (and a server worker) indefinitely. The code-sending logic
# then reports "could not send" honestly.
EMAIL_TIMEOUT = int(env("EMAIL_TIMEOUT", "10"))

# Gmail API (OAuth client of type "Desktop app"; refresh token from
# `python manage.py gmail_authorize`).
# "Continue with Google": the OAuth *Web application* client ID from Google
# Cloud (APIs & Services -> Credentials). Public, not a secret. Leave empty
# to hide the Google button. It always looks like
# "123456789012-abc...xyz.apps.googleusercontent.com"; a value without the
# number at the front is incomplete and Google rejects it.
GOOGLE_CLIENT_ID = env("GOOGLE_CLIENT_ID", "").strip()

GMAIL_CLIENT_ID = env("GMAIL_CLIENT_ID", "")
GMAIL_CLIENT_SECRET = env("GMAIL_CLIENT_SECRET", "")
GMAIL_REFRESH_TOKEN = env("GMAIL_REFRESH_TOKEN", "")
if EMAIL_BACKEND.endswith("GmailAPIBackend"):
    _missing = [n for n in ("GMAIL_CLIENT_ID", "GMAIL_CLIENT_SECRET", "GMAIL_REFRESH_TOKEN") if not globals()[n]]
    if _missing:
        raise ImproperlyConfigured(f"EMAIL_BACKEND is the Gmail API but these are not set: {', '.join(_missing)}")

# ---------------------------------------------------------------------------
# Logging — write to stdout so the hosting platform's log viewer shows it.
# ---------------------------------------------------------------------------
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": env("DJANGO_LOG_LEVEL", "INFO")},
}

# ---------------------------------------------------------------------------
# Security
# ---------------------------------------------------------------------------
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
# Sessions last 12 hours — a financial app should not stay logged in for weeks.
SESSION_COOKIE_AGE = 60 * 60 * 12
CSRF_COOKIE_SAMESITE = "Lax"
# The SPA reads the CSRF cookie and sends it in the X-CSRFToken header.
CSRF_COOKIE_HTTPONLY = False
X_FRAME_OPTIONS = "DENY"
# Google's sign-in button checks which site it is on from the Referer
# header. Django's default ("same-origin") sends no Referer to Google, so the
# button fails. This policy sends only the site's address (never the page
# path) to other sites.
SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"
# "Continue with Google" opens a Google pop-up that must be able to report
# back to this page; plain "same-origin" (Django's default) would block it.
SECURE_CROSS_ORIGIN_OPENER_POLICY = "same-origin-allow-popups"
SECURE_CONTENT_TYPE_NOSNIFF = True

if not DEBUG:
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_SSL_REDIRECT = env_bool("DJANGO_SECURE_SSL_REDIRECT", True)
    # Platform health checks call the app over plain HTTP from inside the network.
    SECURE_REDIRECT_EXEMPT = [r"^api/health/$"]
    SECURE_HSTS_SECONDS = 60 * 60 * 24 * 30
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
