"""
Check the M-Pesa (Daraja) settings without printing any secret.

    python manage.py check_mpesa                   # settings + access token
    python manage.py check_mpesa --phone 0712345678   # also send a KES 1 prompt

The prompt goes to the phone given, so use your own number.
"""
from django.conf import settings
from django.core.management.base import BaseCommand

from apps.accounts.phone import normalize_phone
from apps.payments import mpesa
from apps.payments.services import callback_url

# Safaricom publishes these for everyone testing on the sandbox.
SANDBOX_SHORTCODE = "174379"
SANDBOX_PASSKEY_START = "bfb279f9"


class Command(BaseCommand):
    help = "Check the M-Pesa Daraja settings, optionally by sending a KES 1 STK prompt to your phone."

    def add_arguments(self, parser):
        parser.add_argument("--phone", help="Your Safaricom number: sends a real KES 1 prompt to it.")

    def ok(self, text):
        self.stdout.write(self.style.SUCCESS(f"  OK    {text}"))

    def bad(self, text):
        self.stdout.write(self.style.ERROR(f"  FIX   {text}"))

    def handle(self, *args, **options):
        s = settings
        self.stdout.write(f"M-Pesa environment: {s.MPESA_ENV}")
        problems = 0
        for name in ("MPESA_CONSUMER_KEY", "MPESA_CONSUMER_SECRET", "MPESA_SHORTCODE", "MPESA_PASSKEY"):
            if getattr(s, name):
                self.ok(f"{name} is set ({len(getattr(s, name))} characters)")
            else:
                self.bad(f"{name} is empty")
                problems += 1
        if problems:
            self.stdout.write("Payments run in test mode until all four are set.")
            return

        if s.MPESA_ENV == "sandbox":
            if s.MPESA_SHORTCODE != SANDBOX_SHORTCODE:
                self.bad(f"On the sandbox, MPESA_SHORTCODE should be {SANDBOX_SHORTCODE}.")
            elif not s.MPESA_PASSKEY.startswith(SANDBOX_PASSKEY_START) or len(s.MPESA_PASSKEY) != 64:
                self.bad("MPESA_PASSKEY is not the sandbox passkey for 174379. Copy it from the Daraja "
                         "portal: APIs > M-Pesa Express > Simulate (it starts with bfb279f9, 64 characters).")
            else:
                self.ok("Shortcode and passkey are the sandbox pair")
        if s.MPESA_TRANSACTION_TYPE not in ("CustomerPayBillOnline", "CustomerBuyGoodsOnline"):
            self.bad("MPESA_TRANSACTION_TYPE must be CustomerPayBillOnline or CustomerBuyGoodsOnline.")

        if mpesa.reversal_configured():
            self.ok("Reversals are sent through Daraja (initiator and security credential set)")
        else:
            self.stdout.write("  NOTE  No MPESA_REVERSAL_INITIATOR/SECURITY_CREDENTIAL: staff reverse payments on "
                              "the M-Pesa portal and record the receipt in the admin.")

        url = callback_url("stk")
        if s.MPESA_CALLBACK_BASE_URL.startswith("https://"):
            self.ok("Callback address is public https (results arrive by callback)")
        else:
            self.stdout.write("  NOTE  No public https address here: results are fetched by asking Safaricom.")

        try:
            mpesa.access_token()
            self.ok("Safaricom accepted the consumer key and secret")
        except mpesa.MpesaError as error:
            self.bad(f"Access token: {error} Check the key/secret and that MPESA_ENV matches them.")
            return

        if not options["phone"]:
            self.stdout.write("Add --phone 07XXXXXXXX to send a KES 1 prompt to your own phone.")
            return
        try:
            result = mpesa.stk_push(phone=normalize_phone(options["phone"]), amount=1, account_reference="SafeDeal",
                                    description="Test", callback_url=url)
        except mpesa.MpesaError as error:
            self.bad(f"STK Push: {error}")
            return
        except Exception as error:  # a badly written number
            self.bad(f"Phone number: {error}")
            return
        self.ok(f"Prompt sent (CheckoutRequestID {result['checkout_request_id']}). Check your phone.")
