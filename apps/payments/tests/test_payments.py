"""Paying into escrow, the delivery steps, and paying out.

Most tests use test mode (no M-Pesa keys: payments are simulated). The
MpesaModeTests class switches the keys on and replaces the calls to
Safaricom with fakes, then plays Safaricom's callbacks against our URLs.
"""
from datetime import timedelta
from decimal import Decimal
from unittest import mock

from django.core.management import call_command
from django.db import IntegrityError
from django.db import transaction as db_transaction
from django.test import TestCase, override_settings
from django.utils import timezone

from apps.notifications.models import Notification
from apps.payments import mpesa, services
from apps.payments.models import Payment, Payout
from apps.transactions.models import Transaction
from apps.transactions.tests.test_transactions import DealTestCase


class TestModePaymentTests(DealTestCase):
    def setUp(self):
        super().setUp()
        self.ref = self.accepted_deal()
        self.client_buyer = self.client_for(self.buyer)

    def start(self, user=None, phone="0712345678"):
        return self.client_for(user or self.buyer).post(
            f"/api/transactions/{self.ref}/pay/", {"phone_number": phone}, format="json",
        )

    def test_buyer_pays_and_payment_is_secured(self):
        res = self.start()
        self.assertEqual(res.status_code, 201, res.content)
        payment = res.json()
        self.assertEqual(payment["status"], "pending")
        self.assertEqual(payment["provider"], "simulated")
        self.assertEqual(payment["amount"], "45225.00")  # price + 0.5% fee, always paid by the buyer
        self.assertEqual(payment["phone"], "0712 *** 678")

        deal = self.client_buyer.post(f"/api/payments/{payment['id']}/simulate/", {"approve": True}, format="json").json()
        self.assertEqual(deal["status"], "awaiting_dispatch")
        self.assertIsNotNone(deal["dispatch_by"])
        self.assertEqual(deal["payment"]["attempts"][0]["status"], "success")
        self.assertTrue(deal["payment"]["attempts"][0]["mpesa_receipt"].startswith("SIM"))
        self.assertTrue(deal["can_dispute"])
        actions = [e["action"] for e in deal["timeline"]]
        self.assertEqual(actions[-2:], ["payment_secured", "status_changed"])
        self.assertTrue(Notification.objects.filter(user=self.seller, title__startswith="Payment secured").exists())
        # The seller sees the secured payment but can't pay or see failed attempts.
        seller_view = self.client_for(self.seller).get(f"/api/transactions/{self.ref}/").json()
        self.assertFalse(seller_view["payment"]["can_pay"])
        self.assertTrue(seller_view["can_dispatch"])

    def test_declined_prompt_keeps_deal_waiting(self):
        payment = self.start().json()
        self.client_buyer.post(f"/api/payments/{payment['id']}/simulate/", {"approve": False}, format="json")
        self.assertEqual(Payment.objects.get().status, "cancelled")
        self.assertEqual(Transaction.objects.get(reference=self.ref).status, "awaiting_payment")
        self.assertEqual(self.start().status_code, 201)  # can try again

    def test_one_prompt_at_a_time(self):
        first = self.start().json()
        second = self.start().json()
        self.assertEqual(first["id"], second["id"])
        self.assertEqual(Payment.objects.count(), 1)

    def test_only_the_buyer_pays(self):
        res = self.start(self.seller)
        self.assertEqual(res.status_code, 400)
        self.assertIn("Only the buyer", res.json()["detail"])

    def test_phone_must_be_kenyan_mobile(self):
        res = self.start(phone="+442079460958")
        self.assertEqual(res.status_code, 400)
        self.assertIn("Kenyan mobile", res.json()["detail"])

    def test_payment_status_is_private(self):
        payment = self.start().json()
        self.assertEqual(self.client_for(self.seller).get(f"/api/payments/{payment['id']}/").status_code, 404)
        self.assertEqual(self.client_buyer.get(f"/api/payments/{payment['id']}/").json()["status"], "pending")

    def test_cannot_cancel_after_payment(self):
        self.pay(self.ref)
        res = self.client_buyer.post(f"/api/transactions/{self.ref}/cancel/")
        self.assertEqual(res.status_code, 400)


class DeliveryTests(DealTestCase):
    def setUp(self):
        super().setUp()
        self.ref = self.paid_deal()
        self.url = f"/api/transactions/{self.ref}/"

    def post(self, user, action, data=None):
        return self.client_for(user).post(self.url + action + "/", data or {}, format="json")

    def dispatch(self):
        return self.post(self.seller, "dispatch", {"method": "courier", "courier": "G4S", "tracking_number": "G4S-123"})

    def test_happy_path_releases_money_to_seller(self):
        res = self.dispatch()
        self.assertEqual(res.status_code, 200, res.content)
        self.assertEqual(res.json()["status"], "shipped")
        self.assertEqual(res.json()["shipment"]["tracking_number"], "G4S-123")

        res = self.post(self.seller, "delivered")
        self.assertEqual(res.json()["status"], "awaiting_confirmation")
        self.assertIsNotNone(res.json()["confirm_by"])

        res = self.post(self.buyer, "confirm")
        self.assertEqual(res.status_code, 200, res.content)
        self.assertEqual(res.json()["status"], "completed")

        payout = Payout.objects.get()
        self.assertEqual((payout.kind, payout.recipient, payout.status), ("release", self.seller, "success"))
        self.assertEqual(payout.amount, Decimal("45000"))  # the buyer paid the fee
        seller_view = self.client_for(self.seller).get(self.url).json()
        self.assertEqual(seller_view["payment"]["payouts"][0]["status"], "success")
        self.assertEqual(seller_view["timeline"][-1]["action"], "payout_sent")

    def test_buyer_can_confirm_straight_from_shipped(self):
        self.dispatch()
        self.assertEqual(self.post(self.buyer, "confirm").json()["status"], "completed")

    def test_only_seller_dispatches_and_courier_is_required(self):
        self.assertEqual(self.post(self.buyer, "dispatch", {"method": "courier", "courier": "G4S"}).status_code, 400)
        res = self.post(self.seller, "dispatch", {"method": "courier"})
        self.assertEqual(res.status_code, 400)
        self.assertIn("courier", res.json()["detail"])
        self.assertEqual(self.post(self.seller, "dispatch", {"method": "in_person"}).status_code, 200)

    def test_seller_cannot_confirm_for_the_buyer(self):
        self.dispatch()
        self.assertEqual(self.post(self.seller, "confirm").status_code, 400)

    def test_inspection_time_ends_with_release(self):
        self.dispatch()
        self.post(self.buyer, "delivered")
        Transaction.objects.filter(reference=self.ref).update(confirm_by=timezone.now() - timedelta(minutes=1))
        call_command("process_deadlines", stdout=open("/dev/null", "w"))
        deal = Transaction.objects.get(reference=self.ref)
        self.assertEqual(deal.status, "completed")
        self.assertEqual(deal.payouts.get().kind, "release")

    def test_missed_dispatch_deadline_refunds_buyer(self):
        Transaction.objects.filter(reference=self.ref).update(dispatch_by=timezone.now() - timedelta(minutes=1))
        data = self.client_for(self.buyer).get(self.url).json()
        self.assertEqual(data["status"], "refunded")
        refund = Payout.objects.get()
        self.assertEqual((refund.kind, refund.recipient, refund.amount), ("refund", self.buyer, Decimal("45225")))

    def test_seller_can_refund_before_dispatch(self):
        res = self.post(self.seller, "refund", {"reason": "Out of stock"})
        self.assertEqual(res.status_code, 200, res.content)
        self.assertEqual(res.json()["status"], "refunded")
        self.assertEqual(Payout.objects.get().kind, "refund")
        self.dispatch()  # too late now
        self.assertEqual(Transaction.objects.get(reference=self.ref).status, "refunded")

    def test_escrow_settles_only_once(self):
        self.dispatch()
        self.post(self.buyer, "confirm")
        deal = Transaction.objects.get(reference=self.ref)
        with self.assertRaises(IntegrityError), db_transaction.atomic():
            Payout.objects.create(transaction=deal, kind="refund", recipient=self.buyer, amount=1, provider="manual")


MPESA_KEYS = dict(
    MPESA_CONSUMER_KEY="key", MPESA_CONSUMER_SECRET="secret", MPESA_SHORTCODE="174379", MPESA_PASSKEY="passkey",
    MPESA_CALLBACK_SECRET="callback-secret",
)


def stk_body(checkout_id, code=0, amount=45225, receipt="TLK123ABC"):
    callback = {"MerchantRequestID": "m-1", "CheckoutRequestID": checkout_id, "ResultCode": code,
                "ResultDesc": "The service request is processed successfully." if code == 0 else "Request cancelled by user"}
    if code == 0:
        callback["CallbackMetadata"] = {"Item": [
            {"Name": "Amount", "Value": amount}, {"Name": "MpesaReceiptNumber", "Value": receipt},
            {"Name": "TransactionDate", "Value": 20261210120000}, {"Name": "PhoneNumber", "Value": 254712345678},
        ]}
    return {"Body": {"stkCallback": callback}}


@override_settings(**MPESA_KEYS)
class MpesaModeTests(DealTestCase):
    def setUp(self):
        super().setUp()
        self.ref = self.accepted_deal()
        patcher = mock.patch.object(mpesa, "stk_push", return_value={
            "merchant_request_id": "m-1", "checkout_request_id": "ws_CO_1",
        })
        self.stk_push = patcher.start()
        self.addCleanup(patcher.stop)

    def start(self):
        res = self.client_for(self.buyer).post(f"/api/transactions/{self.ref}/pay/", {"phone_number": "0712 345 678"},
                                               format="json")
        self.assertEqual(res.status_code, 201, res.content)
        return res.json()

    def callback(self, body, secret="callback-secret"):
        return self.client.post(f"/api/payments/callbacks/{secret}/stk/", body, content_type="application/json")

    def test_stk_push_request(self):
        payment = self.start()
        self.assertEqual(payment["provider"], "mpesa")
        kwargs = self.stk_push.call_args.kwargs
        self.assertEqual((kwargs["phone"], kwargs["amount"], kwargs["account_reference"]),
                         ("+254712345678", Decimal("45225"), self.ref))
        self.assertTrue(kwargs["callback_url"].endswith("/api/payments/callbacks/callback-secret/stk/"))

    def test_success_callback_secures_payment(self):
        self.start()
        res = self.callback(stk_body("ws_CO_1"))
        self.assertEqual(res.json(), {"ResultCode": 0, "ResultDesc": "Accepted"})
        payment = Payment.objects.get()
        self.assertEqual((payment.status, payment.mpesa_receipt), ("success", "TLK123ABC"))
        self.assertEqual(Transaction.objects.get(reference=self.ref).status, "awaiting_dispatch")
        # Safaricom may send it twice: nothing happens the second time.
        self.callback(stk_body("ws_CO_1"))
        self.assertEqual(Transaction.objects.get(reference=self.ref).events.filter(action="payment_secured").count(), 1)

    def test_cancelled_callback(self):
        self.start()
        self.callback(stk_body("ws_CO_1", code=1032))
        self.assertEqual(Payment.objects.get().status, "cancelled")
        self.assertEqual(Transaction.objects.get(reference=self.ref).status, "awaiting_payment")

    def test_wrong_secret_is_404(self):
        self.start()
        self.assertEqual(self.callback(stk_body("ws_CO_1"), secret="guess").status_code, 404)
        self.assertEqual(Payment.objects.get().status, "pending")

    def test_amount_mismatch_is_not_accepted(self):
        self.start()
        self.callback(stk_body("ws_CO_1", amount=1))
        self.assertEqual(Payment.objects.get().status, "failed")
        self.assertEqual(Transaction.objects.get(reference=self.ref).status, "awaiting_payment")

    def test_status_check_asks_safaricom_when_callback_is_late(self):
        payment = self.start()
        Payment.objects.update(created_at=timezone.now() - timedelta(seconds=30))
        with mock.patch.object(mpesa, "stk_query", return_value={"result_code": 0, "result_desc": "ok"}) as query:
            data = self.client_for(self.buyer).get(f"/api/payments/{payment['id']}/").json()
        query.assert_called_once_with("ws_CO_1")
        self.assertEqual(data["status"], "success")
        self.assertEqual(Transaction.objects.get(reference=self.ref).status, "awaiting_dispatch")

    def test_still_processing_is_not_a_failure(self):
        payment = self.start()
        Payment.objects.update(created_at=timezone.now() - timedelta(seconds=30))
        response = mock.Mock(status_code=200)
        response.json.return_value = {"ResultCode": "4999", "ResultDesc": "The transaction is still under processing"}
        with mock.patch.object(mpesa, "access_token", return_value="t"), \
                mock.patch.object(mpesa.requests, "post", return_value=response):
            data = self.client_for(self.buyer).get(f"/api/payments/{payment['id']}/").json()
        self.assertEqual(data["status"], "pending")

    def test_wrong_pin_gets_a_clear_message(self):
        self.start()
        self.callback(stk_body("ws_CO_1", code=2001))
        payment = Payment.objects.get()
        self.assertEqual(payment.status, "failed")
        self.assertIn("PIN entered was wrong", payment.result_desc)

    def test_paid_after_we_gave_up_still_counts(self):
        payment = self.start()
        Payment.objects.update(created_at=timezone.now() - timedelta(minutes=10))
        with mock.patch.object(mpesa, "stk_query", return_value=None):
            self.client_for(self.buyer).get(f"/api/payments/{payment['id']}/")
        self.assertEqual(Payment.objects.get().status, "failed")
        self.callback(stk_body("ws_CO_1"))  # Safaricom: the buyer did pay
        self.assertEqual(Payment.objects.get().status, "success")
        self.assertEqual(Transaction.objects.get(reference=self.ref).status, "awaiting_dispatch")

    def test_failing_status_checks_end_the_wait(self):
        payment = self.start()
        Payment.objects.update(created_at=timezone.now() - timedelta(minutes=10))
        with mock.patch.object(mpesa, "stk_query", side_effect=mpesa.MpesaError("down")):
            data = self.client_for(self.buyer).get(f"/api/payments/{payment['id']}/").json()
        self.assertEqual(data["status"], "failed")

    def test_stk_error_is_shown_and_recorded(self):
        self.stk_push.side_effect = mpesa.MpesaError("M-Pesa is not reachable right now.")
        res = self.client_for(self.buyer).post(f"/api/transactions/{self.ref}/pay/", {"phone_number": "0712345678"},
                                               format="json")
        self.assertEqual(res.status_code, 400)
        self.assertEqual(Payment.objects.get().status, "failed")

    def test_late_payment_on_closed_deal_goes_to_the_wallet(self):
        from apps.wallet.services import summary

        self.start()
        Transaction.objects.filter(reference=self.ref).update(status="cancelled")
        self.callback(stk_body("ws_CO_1"))
        self.assertFalse(Payout.objects.exists())  # nothing sent anywhere
        self.assertEqual(summary(self.buyer)["available"], Decimal("45225"))

    def complete_deal(self):
        self.start()
        self.callback(stk_body("ws_CO_1"))
        client = self.client_for(self.seller)
        client.post(f"/api/transactions/{self.ref}/dispatch/", {"method": "in_person"}, format="json")
        self.client_for(self.buyer).post(f"/api/transactions/{self.ref}/confirm/")

    def withdraw(self, amount="45000"):
        return self.client_for(self.seller).post("/api/wallet/withdraw/", {"amount": amount}, format="json")

    def test_release_goes_to_the_sellers_wallet_not_mpesa(self):
        self.complete_deal()
        release = Payout.objects.get()
        self.assertEqual((release.kind, release.provider, release.status), ("release", "wallet", "success"))
        self.assertEqual(Transaction.objects.get(reference=self.ref).status, "completed")

    def test_without_b2c_withdrawals_wait_for_staff(self):
        self.complete_deal()
        res = self.withdraw()
        self.assertEqual(res.status_code, 201, res.content)
        payout = Payout.objects.get(kind="withdrawal")
        self.assertEqual((payout.provider, payout.status), ("manual", "pending"))
        self.assertEqual(res.json()["wallet"]["withdrawing"], "45000.00")
        services.finish_payout(payout, success=True, receipt="TLM999", staff_user=self.buyer)
        wallet = self.client_for(self.seller).get("/api/wallet/").json()
        self.assertEqual((wallet["available"], wallet["withdrawing"], wallet["withdrawn"]), ("0.00", "0.00", "45000.00"))

    @override_settings(MPESA_B2C_SHORTCODE="600000", MPESA_B2C_INITIATOR="testapi",
                       MPESA_B2C_SECURITY_CREDENTIAL="cred")
    def test_b2c_withdrawal_and_result_callback(self):
        self.complete_deal()
        with mock.patch.object(mpesa, "b2c_payment", return_value="AG_1") as b2c, \
                self.captureOnCommitCallbacks(execute=True):
            self.withdraw("20000")
        payout = Payout.objects.get(kind="withdrawal")
        b2c.assert_called_once()
        self.assertEqual(b2c.call_args.kwargs["originator_id"], str(payout.reference))
        self.assertEqual(b2c.call_args.kwargs["phone"], self.seller.phone_number)  # own number only
        self.assertEqual((payout.provider, payout.status, payout.conversation_id), ("mpesa", "pending", "AG_1"))

        body = {"Result": {"ResultType": 0, "ResultCode": 0, "ResultDesc": "ok",
                           "OriginatorConversationID": str(payout.reference), "ConversationID": "AG_1",
                           "TransactionID": "TLP777"}}
        self.client.post("/api/payments/callbacks/callback-secret/b2c/result/", body, content_type="application/json")
        payout.refresh_from_db()
        self.assertEqual((payout.status, payout.mpesa_receipt), ("success", "TLP777"))
        wallet = self.client_for(self.seller).get("/api/wallet/").json()
        self.assertEqual((wallet["available"], wallet["withdrawn"]), ("25000.00", "20000.00"))

    @override_settings(MPESA_B2C_SHORTCODE="600000", MPESA_B2C_INITIATOR="testapi",
                       MPESA_B2C_SECURITY_CREDENTIAL="cred")
    def test_failed_withdrawal_returns_the_money(self):
        self.complete_deal()
        with mock.patch.object(mpesa, "b2c_payment", side_effect=mpesa.MpesaError("down")), \
                self.captureOnCommitCallbacks(execute=True):
            self.withdraw()
        self.assertEqual(Payout.objects.get(kind="withdrawal").status, "failed")
        wallet = self.client_for(self.seller).get("/api/wallet/").json()
        self.assertEqual((wallet["available"], wallet["withdrawing"]), ("45000.00", "0.00"))


@override_settings(MPESA_CONSUMER_KEY="", MPESA_B2C_SHORTCODE="")
class MpesaHelpersTests(TestCase):
    def test_msisdn(self):
        self.assertEqual(mpesa.msisdn("+254712345678"), "254712345678")
        self.assertEqual(mpesa.msisdn("+254112345678"), "254112345678")
        with self.assertRaises(mpesa.MpesaError):
            mpesa.msisdn("+442079460958")

    @override_settings(MPESA_SHORTCODE="174379", MPESA_PASSKEY="abc")
    def test_stk_password(self):
        import base64

        self.assertEqual(base64.b64decode(mpesa._stk_password("20261210120000")).decode(), "174379abc20261210120000")

    def test_wrong_credentials_message(self):
        message = mpesa._refusal_message({"errorCode": "500.001.1001", "errorMessage": "Wrong credentials"})
        self.assertIn("paybill details", message)

    @override_settings(MPESA_CALLBACK_BASE_URL="http://localhost:5173", MPESA_CALLBACK_SECRET="s")
    def test_callback_url_is_always_https(self):
        self.assertTrue(services.callback_url("stk").startswith("https://"))

    def test_parse_stk_callback(self):
        parsed = mpesa.parse_stk_callback(stk_body("ws_CO_9"))
        self.assertEqual((parsed["checkout_request_id"], parsed["result_code"], parsed["receipt"], parsed["amount"]),
                         ("ws_CO_9", 0, "TLK123ABC", 45225))
        self.assertEqual(mpesa.parse_stk_callback(stk_body("ws_CO_9", code=1032))["receipt"], "")

    def test_modes(self):
        self.assertEqual(services.payment_mode(), "simulated")
        with self.settings(**MPESA_KEYS):
            self.assertEqual(services.payment_mode(), "mpesa")
            self.assertEqual(services.payout_mode(), "manual")


class WalletDepositAndPayTests(DealTestCase):
    """Deposit from M-Pesa into the wallet, then pay a deal from the wallet."""

    def setUp(self):
        super().setUp()
        self.ref = self.accepted_deal()
        self.buyer_client = self.client_for(self.buyer)

    def deposit(self, amount, phone="0712345678"):
        return self.buyer_client.post("/api/wallet/deposit/", {"amount": amount, "phone_number": phone}, format="json")

    def approve(self, payment_id, approve=True):
        return self.buyer_client.post(f"/api/payments/{payment_id}/simulate/", {"approve": approve}, format="json")

    def test_deposit_adds_to_available(self):
        payment = self.deposit(50000).json()
        self.assertEqual((payment["purpose"], payment["status"], payment["deal"]), ("deposit", "pending", None))
        result = self.approve(payment["id"]).json()
        self.assertEqual(result["payment"]["status"], "success")
        self.assertEqual(result["wallet"]["available"], "50000.00")
        self.assertEqual(result["wallet"]["deposited"], "50000.00")
        kinds = [h["kind"] for h in self.buyer_client.get("/api/wallet/history/").json()["results"]]
        self.assertIn("deposit_received", kinds)
        from apps.wallet.services import assert_ledger_balances

        assert_ledger_balances()

    def test_declined_deposit_adds_nothing(self):
        payment = self.deposit(1000).json()
        result = self.approve(payment["id"], approve=False).json()
        self.assertEqual(result["payment"]["status"], "cancelled")
        self.assertEqual(result["wallet"]["available"], "0.00")

    def test_deposit_limits(self):
        self.assertEqual(self.deposit(5).status_code, 400)
        self.assertEqual(self.deposit(10.5).status_code, 400)
        self.assertEqual(self.deposit(200000).status_code, 400)
        self.assertEqual(self.deposit(100, phone="+442079460958").status_code, 400)

    def test_pay_deal_from_wallet(self):
        res = self.buyer_client.post(f"/api/transactions/{self.ref}/pay-from-wallet/")
        self.assertEqual(res.status_code, 400)  # nothing in the wallet yet
        self.assertIn("Your wallet has KES 0", res.json()["detail"])

        self.approve(self.deposit(50000).json()["id"])
        deal = self.buyer_client.get(f"/api/transactions/{self.ref}/").json()
        self.assertEqual(deal["payment"]["wallet_available"], "50000.00")
        deal = self.buyer_client.post(f"/api/transactions/{self.ref}/pay-from-wallet/").json()
        self.assertEqual(deal["status"], "awaiting_dispatch")
        self.assertEqual(deal["payment"]["attempts"][0]["provider"], "wallet")
        wallet = self.buyer_client.get("/api/wallet/").json()
        self.assertEqual((wallet["available"], wallet["protected"]), ("4775.00", "45225.00"))
        # Paying twice is refused.
        self.assertEqual(self.buyer_client.post(f"/api/transactions/{self.ref}/pay-from-wallet/").status_code, 400)

    def test_only_the_buyer_pays_from_wallet(self):
        res = self.client_for(self.seller).post(f"/api/transactions/{self.ref}/pay-from-wallet/")
        self.assertEqual(res.status_code, 400)

    def test_works_with_a_real_session_sign_in(self):
        """Through a browser session request.user is a lazy object, not a User."""
        from rest_framework.test import APIClient

        client = APIClient()
        client.force_login(self.buyer)
        res = client.post("/api/wallet/deposit/", {"amount": 50000, "phone_number": "0712345678"}, format="json")
        self.assertEqual(res.status_code, 201, res.content)
        client.post(f"/api/payments/{res.json()['id']}/simulate/", {"approve": True}, format="json")
        res = client.post(f"/api/transactions/{self.ref}/pay-from-wallet/")
        self.assertEqual(res.status_code, 200, res.content)
        self.assertEqual(res.json()["status"], "awaiting_dispatch")
