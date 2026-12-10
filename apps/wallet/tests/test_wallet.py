"""The wallet and its ledger: every rule from the brief, checked through the API."""
from decimal import Decimal

from django.core.exceptions import ValidationError

from apps.transactions.models import Transaction
from apps.transactions.tests.test_transactions import DealTestCase
from apps.wallet import services
from apps.wallet.models import Journal, LedgerEntry


class WalletTests(DealTestCase):
    """Seller's deal for KES 45,000, buyer pays the 2.5% fee: buyer pays 46,125."""

    def wallet(self, user):
        return self.client_for(user).get("/api/wallet/").json()

    def kinds(self, user):
        return [j["kind"] for j in self.client_for(user).get("/api/wallet/history/").json()["results"]]

    def finish(self, ref):
        self.client_for(self.seller).post(f"/api/transactions/{ref}/dispatch/", {"method": "in_person"}, format="json")
        return self.client_for(self.buyer).post(f"/api/transactions/{ref}/confirm/").json()

    def tearDown(self):
        services.assert_ledger_balances()  # after every test, the books add up to zero

    def test_new_wallet_is_empty(self):
        w = self.wallet(self.buyer)
        self.assertEqual((w["available"], w["protected"], w["pending_releases"]), ("0.00", "0.00", "0.00"))
        self.assertIn("at least", w["withdraw_blocked_reason"])

    def test_payment_is_protected_not_available(self):
        ref = self.paid_deal()
        buyer, seller = self.wallet(self.buyer), self.wallet(self.seller)
        self.assertEqual((buyer["protected"], buyer["available"]), ("46125.00", "0.00"))
        # The buyer's payment does not become the seller's money.
        self.assertEqual((seller["available"], seller["incoming_protected"]), ("0.00", "45000.00"))
        self.assertEqual(self.kinds(self.buyer), ["funds_protected", "payment_received"])
        self.assertEqual(Transaction.objects.get(reference=ref).status, "awaiting_dispatch")

    def test_protected_money_cannot_be_withdrawn(self):
        self.paid_deal()
        res = self.client_for(self.buyer).post("/api/wallet/withdraw/", {"amount": "1000"}, format="json")
        self.assertEqual(res.status_code, 400)
        res = self.client_for(self.seller).post("/api/wallet/withdraw/", {"amount": "1000"}, format="json")
        self.assertEqual(res.status_code, 400)

    def test_release_flow_and_fee(self):
        ref = self.paid_deal()
        deal = self.finish(ref)
        self.assertEqual(deal["status"], "completed")
        actions = [e["action"] for e in deal["timeline"]]
        self.assertEqual(actions[-2:], ["released", "payout_sent"])  # release pending, then confirmed
        seller = self.wallet(self.seller)
        self.assertEqual((seller["available"], seller["released_to_me"], seller["incoming_protected"]),
                         ("45000.00", "45000.00", "0.00"))
        self.assertEqual((seller["completed_count"], seller["fees_paid"]), (1, "0.00"))
        buyer = self.wallet(self.buyer)
        self.assertEqual((buyer["protected"], buyer["available"], buyer["fees_paid"]), ("0.00", "0.00", "1125.00"))
        self.assertEqual(self.kinds(self.seller)[:2], ["release_confirmed", "release_initiated"])
        self.assertEqual(services.balance(None, "fees"), Decimal("1125"))

    def test_refund_flow(self):
        ref = self.paid_deal()
        self.client_for(self.seller).post(f"/api/transactions/{ref}/refund/", {"reason": "Sold out"}, format="json")
        buyer = self.wallet(self.buyer)
        self.assertEqual((buyer["available"], buyer["refunds_received"], buyer["protected"]),
                         ("46125.00", "46125.00", "0.00"))
        self.assertEqual(self.kinds(self.buyer)[:2], ["refund_confirmed", "refund_initiated"])
        self.assertEqual(Transaction.objects.get(reference=ref).status, "refunded")

    def test_failed_payment_is_recorded(self):
        ref = self.accepted_deal()
        client = self.client_for(self.buyer)
        payment = client.post(f"/api/transactions/{ref}/pay/", {"phone_number": "0712345678"}, format="json").json()
        client.post(f"/api/payments/{payment['id']}/simulate/", {"approve": False}, format="json")
        history = client.get("/api/wallet/history/").json()["results"]
        self.assertEqual(history[0]["kind"], "payment_failed")
        self.assertEqual(history[0]["changes"], [])  # no money moved

    def test_withdraw_only_available_money_to_own_number(self):
        self.finish(self.paid_deal())
        client = self.client_for(self.seller)
        too_much = client.post("/api/wallet/withdraw/", {"amount": "45001"}, format="json")
        self.assertEqual(too_much.status_code, 400)
        self.assertIn("at most", too_much.json()["detail"])
        res = client.post("/api/wallet/withdraw/", {"amount": "40000", "phone_number": "0799999999"}, format="json")
        self.assertEqual(res.status_code, 201, res.content)
        self.assertEqual(res.json()["withdrawal"]["phone"], "0700 *** " + self.seller.phone_number[-3:])
        w = self.wallet(self.seller)
        self.assertEqual((w["available"], w["withdrawn"]), ("5000.00", "40000.00"))

    def test_balances_cannot_be_set_from_the_browser(self):
        self.finish(self.paid_deal())
        client = self.client_for(self.seller)
        for method in (client.put, client.patch):
            self.assertEqual(method("/api/wallet/", {"available": "999999"}, format="json").status_code, 405)
        self.assertEqual(self.wallet(self.seller)["available"], "45000.00")

    def test_wallet_is_private(self):
        from rest_framework.test import APIClient

        self.assertEqual(APIClient().get("/api/wallet/").status_code, 403)

    def test_ledger_rows_are_permanent(self):
        self.paid_deal()
        entry = LedgerEntry.objects.first()
        with self.assertRaises(ValidationError):
            entry.amount = 1
            entry.save()
        with self.assertRaises(ValidationError):
            Journal.objects.first().delete()

    def test_unbalanced_journal_is_refused(self):
        with self.assertRaises(ValueError):
            services.post("payment_received", [("mpesa", None, None, Decimal("-10")),
                                               ("available", self.buyer, None, Decimal("9"))])
