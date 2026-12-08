"""
One-time setup: authorise SafeDeal to send mail as a Gmail account and print
the refresh token to put in GMAIL_REFRESH_TOKEN.

Run it on your own computer (it opens a browser and listens on 127.0.0.1):
    python manage.py gmail_authorize
"""
import base64
import hashlib
import http.server
import json
import secrets
import urllib.parse
import webbrowser

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from apps.notifications.email_backends import TOKEN_URL, _describe, _post

AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
SCOPES = "openid email https://www.googleapis.com/auth/gmail.send"


class Command(BaseCommand):
    help = "Authorise a Gmail account for the Gmail API email backend and print its refresh token."

    def add_arguments(self, parser):
        parser.add_argument("--client-id", default=getattr(settings, "GMAIL_CLIENT_ID", ""))
        parser.add_argument("--client-secret", default=getattr(settings, "GMAIL_CLIENT_SECRET", ""))
        parser.add_argument("--no-browser", action="store_true", help="Only print the link.")

    def handle(self, *args, client_id, client_secret, no_browser, **options):
        if not client_id or not client_secret:
            raise CommandError("Set GMAIL_CLIENT_ID and GMAIL_CLIENT_SECRET in .env (or pass --client-id/--client-secret).")
        if not client_id.strip().endswith(".apps.googleusercontent.com"):
            raise CommandError(
                f"GMAIL_CLIENT_ID looks wrong ({client_id[:30]!r}). Copy the real Client ID from Google Cloud "
                "(Clients → your Desktop client); it ends in .apps.googleusercontent.com."
            )
        client_id, client_secret = client_id.strip(), client_secret.strip()

        state = secrets.token_urlsafe(24)
        verifier = secrets.token_urlsafe(64)
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
        result = {}

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                query = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
                if "code" not in query and "error" not in query:
                    self.send_response(404)
                    self.end_headers()
                    return
                result.update({k: v[0] for k, v in query.items()})
                self.send_response(200)
                self.send_header("Content-Type", "text/plain; charset=utf-8")
                self.end_headers()
                self.wfile.write(b"SafeDeal: done. You can close this tab and return to the terminal.")

            def log_message(self, *args):
                pass

        server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
        redirect_uri = f"http://127.0.0.1:{server.server_port}/"
        url = AUTH_URL + "?" + urllib.parse.urlencode({
            "client_id": client_id,
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "scope": SCOPES,
            "access_type": "offline",
            "prompt": "consent",  # always return a refresh token
            "state": state,
            "code_challenge": challenge,
            "code_challenge_method": "S256",
        })

        self.stdout.write("Open this link and sign in with the Gmail account SafeDeal should send from:\n")
        self.stdout.write(url + "\n")
        if not no_browser:
            webbrowser.open(url)
        self.stdout.write("Waiting for Google to redirect back…")
        try:
            while "code" not in result and "error" not in result:
                server.handle_request()
        finally:
            server.server_close()

        if "error" in result:
            raise CommandError(f"Google returned an error: {result['error']}")
        if result.get("state") != state:
            raise CommandError("State mismatch; the redirect did not come from this request. Try again.")

        data = urllib.parse.urlencode({
            "client_id": client_id,
            "client_secret": client_secret,
            "code": result["code"],
            "code_verifier": verifier,
            "redirect_uri": redirect_uri,
            "grant_type": "authorization_code",
        }).encode()
        status, body = _post(TOKEN_URL, data, {"Content-Type": "application/x-www-form-urlencoded"}, 15)
        if status != 200:
            raise CommandError(f"Token exchange failed ({status}): {_describe(body)}")
        if "refresh_token" not in body:
            raise CommandError("Google did not return a refresh token. Remove the app's access at "
                               "https://myaccount.google.com/permissions and run this again.")

        account = ""
        if body.get("id_token"):
            # Straight from Google over TLS, so the claims need no signature check here.
            claims = body["id_token"].split(".")[1]
            account = json.loads(base64.urlsafe_b64decode(claims + "=" * (-len(claims) % 4))).get("email", "")

        self.stdout.write(self.style.SUCCESS(f"\nAuthorised{' ' + account if account else ''}."))
        self.stdout.write("Add these to .env (locally) or the host's environment variables:\n")
        self.stdout.write("EMAIL_BACKEND=apps.notifications.email_backends.GmailAPIBackend")
        self.stdout.write(f"GMAIL_REFRESH_TOKEN={body['refresh_token']}")
        if account:
            self.stdout.write(f"DEFAULT_FROM_EMAIL=SafeDeal <{account}>")
        self.stdout.write("\nThen check it with: python manage.py sendtestemail you@example.com")
