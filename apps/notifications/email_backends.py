"""
Send Django email through the Gmail API (HTTPS) instead of SMTP.

Hosting platforms often block outbound SMTP ports; the Gmail API is plain
HTTPS, so it works everywhere. Uses only the standard library.

Enable with:
    EMAIL_BACKEND=apps.notifications.email_backends.GmailAPIBackend
    GMAIL_CLIENT_ID=...        (OAuth client of type "Desktop app")
    GMAIL_CLIENT_SECRET=...
    GMAIL_REFRESH_TOKEN=...    (from: python manage.py gmail_authorize)
    DEFAULT_FROM_EMAIL=SafeDeal <the-authorised-gmail-address>

Gmail sends as the account that authorised the token; a different From
address only works if it is a verified "Send mail as" alias of that account.
"""
import base64
import json
import logging
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.core.mail.backends.base import BaseEmailBackend

logger = logging.getLogger(__name__)

TOKEN_URL = "https://oauth2.googleapis.com/token"
SEND_URL = "https://gmail.googleapis.com/gmail/v1/users/me/messages/send"


class GmailAPIError(Exception):
    """Google refused a request. The message never contains secrets."""


# Access tokens last about an hour; share one per process across requests.
_token_lock = threading.Lock()
_token = {"value": None, "expires_at": 0.0}


def _forget_token():
    with _token_lock:
        _token["value"] = None
        _token["expires_at"] = 0.0


def _post(url, data, headers, timeout):
    request = urllib.request.Request(url, data=data, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.status, json.loads(response.read() or b"{}")
    except urllib.error.HTTPError as exc:
        try:
            body = json.loads(exc.read() or b"{}")
        except ValueError:
            body = {}
        return exc.code, body


def _describe(body):
    error = body.get("error")
    if isinstance(error, dict):  # Gmail API style
        return f"{error.get('status', '')} {error.get('message', '')}".strip()
    if error:  # OAuth token endpoint style
        return f"{error}: {body.get('error_description', '')}".strip(": ")
    return "unknown error"


def get_access_token(timeout):
    with _token_lock:
        if _token["value"] and time.time() < _token["expires_at"] - 60:
            return _token["value"]
        data = urllib.parse.urlencode({
            "client_id": settings.GMAIL_CLIENT_ID,
            "client_secret": settings.GMAIL_CLIENT_SECRET,
            "refresh_token": settings.GMAIL_REFRESH_TOKEN,
            "grant_type": "refresh_token",
        }).encode()
        status, body = _post(TOKEN_URL, data, {"Content-Type": "application/x-www-form-urlencoded"}, timeout)
        if status != 200 or "access_token" not in body:
            hint = ""
            if body.get("error") == "invalid_grant":
                hint = (" The refresh token was revoked or expired; run "
                        "'python manage.py gmail_authorize' again.")
            raise GmailAPIError(f"Could not get a Gmail access token ({status}): {_describe(body)}.{hint}")
        _token["value"] = body["access_token"]
        _token["expires_at"] = time.time() + int(body.get("expires_in", 3600))
        return _token["value"]


class GmailAPIBackend(BaseEmailBackend):
    def __init__(self, fail_silently=False, timeout=None, **kwargs):
        super().__init__(fail_silently=fail_silently, **kwargs)
        missing = [name for name in ("GMAIL_CLIENT_ID", "GMAIL_CLIENT_SECRET", "GMAIL_REFRESH_TOKEN")
                   if not getattr(settings, name, "")]
        if missing:
            raise ImproperlyConfigured(f"GmailAPIBackend needs: {', '.join(missing)}")
        self.timeout = timeout or getattr(settings, "EMAIL_TIMEOUT", None) or 10

    def send_messages(self, email_messages):
        sent = 0
        for message in email_messages:
            if not message.recipients():
                continue
            try:
                self._send(message)
                sent += 1
            except Exception:
                if not self.fail_silently:
                    raise
                logger.exception("Gmail API send failed")
        return sent

    def _send(self, message):
        mime = message.message()
        if message.bcc:
            # Django leaves Bcc out of the headers; Gmail reads recipients from
            # the headers and strips Bcc before delivery.
            mime["Bcc"] = ", ".join(message.bcc)
        raw = base64.urlsafe_b64encode(mime.as_bytes(linesep="\r\n")).decode("ascii")
        payload = json.dumps({"raw": raw}).encode()

        for attempt in (1, 2):
            headers = {
                "Authorization": f"Bearer {get_access_token(self.timeout)}",
                "Content-Type": "application/json",
            }
            status, body = _post(SEND_URL, payload, headers, self.timeout)
            if status == 401 and attempt == 1:
                _forget_token()  # token revoked early; get a fresh one once
                continue
            if status != 200:
                raise GmailAPIError(f"Gmail API refused the message ({status}): {_describe(body)}")
            return body.get("id")
