import base64
import email
import json
from unittest import mock

from django.core.exceptions import ImproperlyConfigured
from django.core.mail import EmailMessage, send_mail
from django.test import SimpleTestCase, override_settings

from apps.notifications import email_backends
from apps.notifications.email_backends import GmailAPIBackend, GmailAPIError

GMAIL = dict(
    EMAIL_BACKEND="apps.notifications.email_backends.GmailAPIBackend",
    GMAIL_CLIENT_ID="cid",
    GMAIL_CLIENT_SECRET="secret",
    GMAIL_REFRESH_TOKEN="refresh",
)


def token_ok(token="tok1"):
    return 200, {"access_token": token, "expires_in": 3600}


@override_settings(**GMAIL)
class GmailAPIBackendTests(SimpleTestCase):
    def setUp(self):
        email_backends._forget_token()
        patcher = mock.patch.object(email_backends, "_post")
        self.post = patcher.start()
        self.addCleanup(patcher.stop)

    def sent_message(self, call_index=-1):
        payload = json.loads(self.post.call_args_list[call_index].args[1])
        return email.message_from_bytes(base64.urlsafe_b64decode(payload["raw"]))

    def test_sends_raw_message_with_bearer_token(self):
        self.post.side_effect = [token_ok(), (200, {"id": "m1"})]
        self.assertEqual(send_mail("Your code", "123456", "SafeDeal <a@gmail.com>", ["b@example.com"]), 1)

        url, _, headers, _ = self.post.call_args_list[1].args
        self.assertEqual(url, email_backends.SEND_URL)
        self.assertEqual(headers["Authorization"], "Bearer tok1")
        msg = self.sent_message()
        self.assertEqual(msg["To"], "b@example.com")
        self.assertEqual(msg["Subject"], "Your code")
        self.assertIn("123456", msg.get_payload())

    def test_access_token_is_reused(self):
        self.post.side_effect = [token_ok(), (200, {}), (200, {})]
        send_mail("a", "b", "a@gmail.com", ["x@example.com"])
        send_mail("a", "b", "a@gmail.com", ["x@example.com"])
        self.assertEqual(self.post.call_count, 3)  # one token fetch, two sends

    def test_bcc_is_passed_as_header(self):
        self.post.side_effect = [token_ok(), (200, {})]
        EmailMessage("s", "b", "a@gmail.com", ["to@example.com"], bcc=["hidden@example.com"]).send()
        self.assertEqual(self.sent_message()["Bcc"], "hidden@example.com")

    def test_401_refreshes_token_once(self):
        self.post.side_effect = [token_ok("old"), (401, {}), token_ok("new"), (200, {})]
        send_mail("a", "b", "a@gmail.com", ["x@example.com"])
        self.assertEqual(self.post.call_args_list[3].args[2]["Authorization"], "Bearer new")

    def test_revoked_refresh_token_raises_with_hint(self):
        self.post.side_effect = [(400, {"error": "invalid_grant", "error_description": "Token has been expired or revoked."})]
        with self.assertRaisesMessage(GmailAPIError, "gmail_authorize"):
            send_mail("a", "b", "a@gmail.com", ["x@example.com"])

    def test_send_error_raises(self):
        self.post.side_effect = [token_ok(), (403, {"error": {"status": "PERMISSION_DENIED", "message": "nope"}})]
        with self.assertRaisesMessage(GmailAPIError, "PERMISSION_DENIED nope"):
            send_mail("a", "b", "a@gmail.com", ["x@example.com"])

    def test_fail_silently(self):
        self.post.side_effect = [token_ok(), (500, {})]
        self.assertEqual(send_mail("a", "b", "a@gmail.com", ["x@example.com"], fail_silently=True), 0)

    @override_settings(GMAIL_REFRESH_TOKEN="")
    def test_missing_settings(self):
        with self.assertRaisesMessage(ImproperlyConfigured, "GMAIL_REFRESH_TOKEN"):
            GmailAPIBackend()


class UpdateEnvFileTests(SimpleTestCase):
    def test_replaces_blank_and_commented_keys_and_adds_new_ones(self):
        import tempfile
        from pathlib import Path

        from apps.notifications.management.commands.gmail_authorize import update_env_file

        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / ".env"
            path.write_text("DJANGO_DEBUG=True\nEMAIL_BACKEND=\n# DEFAULT_FROM_EMAIL=old\nGMAIL_CLIENT_ID=abc\n")
            update_env_file(path, {"EMAIL_BACKEND": "gmail", "DEFAULT_FROM_EMAIL": "SafeDeal <a@b.c>",
                                   "GMAIL_REFRESH_TOKEN": "1//tok"})
            self.assertEqual(path.read_text(), "DJANGO_DEBUG=True\nEMAIL_BACKEND=gmail\n"
                             "DEFAULT_FROM_EMAIL=SafeDeal <a@b.c>\nGMAIL_CLIENT_ID=abc\nGMAIL_REFRESH_TOKEN=1//tok\n")
