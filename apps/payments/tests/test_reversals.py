"""Reversals: staff send an M-Pesa payment back to the number it came from."""
from unittest import mock

from django.test import override_settings

from apps.payments import mpesa, services
from apps.payments.models import Payment, Payout
from apps.payments.tests.test_payments import MPESA_KEYS, stk_body
from apps.transactions.tests.test_transactions import DealTestCase
from apps.wallet.services import assert_ledger_balances

REVERSAL_KEYS = dict(MPESA_KEYS, MPESA_REVERSAL_INITIATOR="testapi", MPESA_REVERSAL_SECURITY_CREDENTIAL="cred")


@override_settings(**REVERSAL_KEYS)
class ReversalTests(DealTestCase):
    def setUp(self):
        super().setUp()
        self.staff = self.make_user("buyer")
        self.staff.is_staff = self.staff.is_superuser = True
        self.staff.save()
        patcher = mock.patch.object(mpesa, "stk_push", return_value={
            "merchant_request_id": "m-1", "checkout_request_id": "ws_CO_D1",
        })
        patcher.start()
        self.addCleanup(patcher.stop)

    def deposit(self, amount=5000):
        res = self.client_for(self.buyer).post("/api/wallet/deposit/", {"amount": amount, "phone_number": "0712345678"},
                                               format="json")
        self.assertEqual(res.status_code, 201, res.content)
        self.client.post("/api/payments/callbacks/callback-secret/stk/",
                         stk_body("ws_CO_D1", amount=amount, receipt="TLD100"), content_type="application/json")
        payment = Payment.objects.get(purpose="deposit")
        self.assertEqual(payment.status, "success")
        return payment

    def reverse(self, payment, user=None, conversation="AG_R1"):
        with mock.patch.object(mpesa, "reversal", return_value=conversation) as call, \
                self.captureOnCommitCallbacks(execute=True):
            res = self.client_for(user or self.staff).post(f"/api/payments/{payment.reference}/reverse/",
                                                           {"reason": "Paid by mistake"}, format="json")
        return res, call

    def wallet(self):
        return self.client_for(self.buyer).get("/api/wallet/").json()

    def result(self, code=0, conversation="AG_R1"):
        body = {"Result": {"ResultType": 0, "ResultCode": code, "ResultDesc": "ok" if code == 0 else "failed",
                           "OriginatorConversationID": "29112-34620561-1", "ConversationID": conversation,
                           "TransactionID": "TLR900"}}
        return self.client.post("/api/payments/callbacks/callback-secret/reversal/result/", body,
                                content_type="application/json")

    def test_reversal_sends_the_money_back(self):
        payment = self.deposit()
        res, call = self.reverse(payment)
        self.assertEqual(res.status_code, 201, res.content)
        call.assert_called_once()
        self.assertEqual((call.call_args.kwargs["receipt"], call.call_args.kwargs["amount"]), ("TLD100", payment.amount))
        payout = Payout.objects.get(kind="reversal")
        self.assertEqual((payout.status, payout.conversation_id, payout.reverses_id), ("pending", "AG_R1", payment.pk))
        self.assertEqual((self.wallet()["available"], self.wallet()["withdrawing"]), ("0.00", "5000.00"))

        self.result(0)
        payout.refresh_from_db()
        self.assertEqual((payout.status, payout.mpesa_receipt), ("success", "TLR900"))
        self.assertEqual((self.wallet()["available"], self.wallet()["withdrawing"]), ("0.00", "0.00"))
        assert_ledger_balances()

    def test_failed_reversal_returns_the_money(self):
        payment = self.deposit()
        self.reverse(payment)
        self.result(1)
        self.assertEqual(Payout.objects.get(kind="reversal").status, "failed")
        self.assertEqual(self.wallet()["available"], "5000.00")
        # A failed reversal can be tried again.
        res, _ = self.reverse(payment, conversation="AG_R2")
        self.assertEqual(res.status_code, 201, res.content)

    def test_refused_by_mpesa_returns_the_money(self):
        payment = self.deposit()
        with mock.patch.object(mpesa, "reversal", side_effect=mpesa.MpesaError("refused")), \
                self.captureOnCommitCallbacks(execute=True):
            self.client_for(self.staff).post(f"/api/payments/{payment.reference}/reverse/", {}, format="json")
        self.assertEqual(Payout.objects.get(kind="reversal").status, "failed")
        self.assertEqual(self.wallet()["available"], "5000.00")

    def test_only_once(self):
        payment = self.deposit()
        self.reverse(payment)
        res, call = self.reverse(payment)
        self.assertEqual(res.status_code, 400)
        call.assert_not_called()

    def test_only_staff(self):
        payment = self.deposit()
        res, call = self.reverse(payment, user=self.buyer)
        self.assertEqual(res.status_code, 403)
        call.assert_not_called()

    def test_money_already_spent_cannot_be_reversed(self):
        payment = self.deposit(50000)
        ref = self.accepted_deal()
        res = self.client_for(self.buyer).post(f"/api/transactions/{ref}/pay-from-wallet/")
        self.assertEqual(res.status_code, 200, res.content)  # most of it is now protected in a deal
        res, call = self.reverse(payment)
        self.assertEqual(res.status_code, 400)
        self.assertIn("available balance", res.json()["detail"])
        call.assert_not_called()

    def test_timeout_returns_the_money(self):
        payment = self.deposit()
        self.reverse(payment)
        self.client.post("/api/payments/callbacks/callback-secret/reversal/timeout/",
                         {"Result": {"ConversationID": "AG_R1"}}, content_type="application/json")
        self.assertEqual(Payout.objects.get(kind="reversal").status, "failed")
        self.assertEqual(self.wallet()["available"], "5000.00")

    @override_settings(MPESA_REVERSAL_INITIATOR="", MPESA_REVERSAL_SECURITY_CREDENTIAL="")
    def test_without_initiator_staff_reverse_by_hand(self):
        payment = self.deposit()
        payout = services.reverse_payment(payment, staff_user=self.staff, reason="Duplicate")
        self.assertEqual((payout.provider, payout.status), ("manual", "pending"))
        services.finish_payout(payout, success=True, receipt="TLR901", staff_user=self.staff)
        self.assertEqual((self.wallet()["available"], self.wallet()["withdrawing"]), ("0.00", "0.00"))

    def test_daraja_request(self):
        with mock.patch.object(mpesa, "_post", return_value={"ResponseCode": "0", "ConversationID": "AG_X"}) as post:
            self.assertEqual(mpesa.reversal(receipt="TLD100", amount=5000, remarks="r",
                                            result_url="https://x/r", timeout_url="https://x/t"), "AG_X")
        path, body = post.call_args.args
        self.assertEqual(path, "/mpesa/reversal/v1/request")
        self.assertEqual((body["CommandID"], body["TransactionID"], body["Amount"], body["ReceiverParty"],
                          body["RecieverIdentifierType"], body["Initiator"]),
                         ("TransactionReversal", "TLD100", 5000, "174379", "11", "testapi"))

    def test_staff_who_are_not_superusers_cannot_reverse(self):
        payment = self.deposit()
        self.staff.is_superuser = False
        self.staff.save()
        res, call = self.reverse(payment)
        self.assertEqual(res.status_code, 403)
        call.assert_not_called()


class TestModeReversalTests(DealTestCase):
    """A test-mode payment (receipt "SIM...") was never seen by Safaricom, so
    it is reversed in test mode even when real reversal keys are set."""

    def test_simulated_payment_is_reversed_without_calling_mpesa(self):
        client = self.client_for(self.buyer)
        res = client.post("/api/wallet/deposit/", {"amount": 3000, "phone_number": "0712345678"}, format="json")
        self.assertEqual(res.status_code, 201, res.content)
        client.post(f"/api/payments/{res.json()['id']}/simulate/", {"approve": True}, format="json")
        payment = Payment.objects.get(purpose="deposit", status="success")
        self.assertEqual(payment.provider, "simulated")

        staff = self.make_user("buyer")
        with override_settings(**REVERSAL_KEYS), mock.patch.object(mpesa, "reversal") as call:
            payout = services.reverse_payment(payment, staff_user=staff, reason="Test")
        call.assert_not_called()
        self.assertEqual((payout.provider, payout.status), ("simulated", "success"))
        assert_ledger_balances()

    def test_wallet_paid_deal_explains_why_it_cannot_be_reversed(self):
        payment = Payment(provider="wallet", status="success", amount=100, payer=self.buyer)
        self.assertIn("wallet", services.check_can_reverse(payment))
