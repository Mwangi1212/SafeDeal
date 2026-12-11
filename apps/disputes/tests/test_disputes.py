from django.test import override_settings

from apps.disputes import services
from apps.disputes.models import Dispute, DisputeMessage, DisputeStatus
from apps.notifications.models import Notification
from apps.transactions.models import Transaction, TransactionStatus
from apps.transactions.tests.test_transactions import DealTestCase

OPEN = {
    "reason": "not_received",
    "description": "I paid two weeks ago and the phone never arrived.",
    "desired_outcome": "full_refund",
}


class DisputeTests(DealTestCase):
    def setUp(self):
        super().setUp()
        self.staff = self.make_user("buyer")
        self.staff.is_staff = self.staff.is_superuser = True
        self.staff.save()
        ref = self.create().data["reference"]
        self.client_for(self.buyer).post(f"/api/transactions/invite/{self.token(ref)}/accept/")
        self.deal = Transaction.objects.get(reference=ref)

    def secure_payment(self):
        # The buyer pays (test mode), which puts the deal in "awaiting dispatch".
        self.pay(self.deal.reference)
        self.deal.refresh_from_db()

    def open(self, user=None, **overrides):
        return self.client_for(user or self.buyer).post(
            "/api/disputes/", {"reference": self.deal.reference, **OPEN, **overrides}, format="json",
        )

    def test_cannot_dispute_before_payment_is_secured(self):
        res = self.open()
        self.assertEqual(res.status_code, 400)
        self.assertIn("once the payment is secured", res.data["detail"])
        detail = self.client_for(self.buyer).get(f"/api/transactions/{self.deal.reference}/").data
        self.assertFalse(detail["can_dispute"])

    def test_buyer_opens_dispute_and_deal_is_frozen(self):
        self.secure_payment()
        self.assertTrue(self.client_for(self.buyer).get(f"/api/transactions/{self.deal.reference}/").data["can_dispute"])
        res = self.open()
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data["status"], "open")
        self.assertTrue(res.data["opened_by_me"])
        self.deal.refresh_from_db()
        self.assertEqual(self.deal.status, TransactionStatus.DISPUTED)
        self.assertTrue(self.deal.events.filter(action="dispute_opened").exists())
        # The seller is told; the buyer (who opened it) is not.
        self.assertTrue(Notification.objects.filter(user=self.seller, kind="dispute").exists())
        self.assertFalse(Notification.objects.filter(user=self.buyer, kind="dispute").exists())
        # The deal page links to the dispute.
        deal = self.client_for(self.seller).get(f"/api/transactions/{self.deal.reference}/").data
        self.assertEqual(deal["dispute"]["reference"], res.data["reference"])

    def test_only_one_dispute_per_deal(self):
        self.secure_payment()
        self.open()
        res = self.open(self.seller, desired_outcome="release_payment")
        self.assertEqual(res.status_code, 400)

    def test_outsider_cannot_open_or_see(self):
        self.secure_payment()
        outsider = self.make_user("buyer")
        self.assertEqual(self.open(outsider).status_code, 404)
        ref = self.open().data["reference"]
        self.assertEqual(self.client_for(outsider).get(f"/api/disputes/{ref}/").status_code, 404)
        self.assertEqual(self.client_for(outsider).get("/api/disputes/").data["count"], 0)

    def test_short_description_rejected(self):
        self.secure_payment()
        res = self.open(description="bad")
        self.assertEqual(res.status_code, 400)
        self.assertIn("description", res.data)

    def test_thread_and_resolution(self):
        self.secure_payment()
        ref = self.open().data["reference"]
        res = self.client_for(self.seller).post(f"/api/disputes/{ref}/messages/", {"body": "I sent it by G4S, tracking 123."}, format="json")
        self.assertEqual(res.status_code, 201)
        self.assertEqual(res.data["messages"][-1]["author_label"], "You")
        buyer_view = self.client_for(self.buyer).get(f"/api/disputes/{ref}/").data
        self.assertEqual(buyer_view["messages"][-1]["author_label"], "Seller")
        self.assertNotIn("staff_note", buyer_view)

        dispute = Dispute.objects.get(reference=ref)
        services.start_review(dispute, self.staff)
        services.resolve(dispute, self.staff, refund=True, note="No proof of delivery was provided.")
        dispute.refresh_from_db()
        self.deal.refresh_from_db()
        self.assertEqual(dispute.status, DisputeStatus.RESOLVED_REFUND)
        # Test mode sends the refund at once, so the deal is already refunded.
        self.assertEqual(self.deal.status, TransactionStatus.REFUNDED)
        refund = self.deal.payouts.get()
        self.assertEqual((refund.kind, refund.recipient, refund.amount), ("refund", self.buyer, self.deal.fees()["buyer_pays"]))
        self.assertTrue(Notification.objects.filter(user=self.buyer, title__startswith="Decision").exists())
        # The thread is closed after the decision.
        res = self.client_for(self.buyer).post(f"/api/disputes/{ref}/messages/", {"body": "Thanks"}, format="json")
        self.assertEqual(res.status_code, 400)

    def test_release_completes_the_deal(self):
        self.secure_payment()
        dispute = Dispute.objects.get(reference=self.open().data["reference"])
        services.resolve(dispute, self.staff, refund=False, note="Delivery was confirmed by the courier.")
        self.deal.refresh_from_db()
        self.assertEqual(self.deal.status, TransactionStatus.COMPLETED)
        release = self.deal.payouts.get()
        self.assertEqual((release.kind, release.recipient), ("release", self.seller))

    def test_list_filters(self):
        self.secure_payment()
        self.open()
        self.assertEqual(self.client_for(self.seller).get("/api/disputes/?status=active").data["count"], 1)
        self.assertEqual(self.client_for(self.seller).get("/api/disputes/?status=resolved").data["count"], 0)

    def test_messages_are_add_only(self):
        self.secure_payment()
        dispute = Dispute.objects.get(reference=self.open().data["reference"])
        message = dispute.messages.first()
        message.body = "changed"
        with self.assertRaises(Exception):
            message.save()
        self.assertTrue(DisputeMessage.objects.filter(pk=message.pk).exclude(body="changed").exists())


# Admin pages link CSS; don't depend on a collectstatic manifest in tests.
@override_settings(STORAGES={
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
})
class DisputeAdminTests(DealTestCase):
    """The Disputes admin: feedback, refunds and reversals, superusers only."""

    def setUp(self):
        super().setUp()
        self.staff = self.make_user("buyer")
        self.staff.is_staff = self.staff.is_superuser = True
        self.staff.save()
        ref = self.create().data["reference"]
        self.client_for(self.buyer).post(f"/api/transactions/invite/{self.token(ref)}/accept/")
        self.deal = Transaction.objects.get(reference=ref)

    secure_payment = DisputeTests.secure_payment
    open = DisputeTests.open

    def admin_post(self, dispute, **data):
        from django.test import Client
        client = Client()
        client.force_login(self.staff)
        form = {"staff_note": "", "decision": "", "message": "",
                "messages-TOTAL_FORMS": "0", "messages-INITIAL_FORMS": "0",
                "messages-MIN_NUM_FORMS": "0", "messages-MAX_NUM_FORMS": "1000", **data}
        return client.post(f"/admin/disputes/dispute/{dispute.pk}/change/", form)

    def opened(self):
        self.secure_payment()
        self.assertEqual(self.open().status_code, 201)
        return Dispute.objects.get(transaction=self.deal)

    def test_typed_message_is_sent_as_feedback(self):
        dispute = self.opened()
        res = self.admin_post(dispute, message="Please upload the courier receipt.")
        self.assertEqual(res.status_code, 302, res.content[:2000])
        message = dispute.messages.get(author_role="staff")
        self.assertEqual(message.body, "Please upload the courier receipt.")
        thread = self.client_for(self.buyer).get(f"/api/disputes/{dispute.reference}/").data["messages"]
        self.assertIn("Please upload the courier receipt.", [m["body"] for m in thread])

    def test_refund_and_reverse_to_mpesa(self):
        dispute = self.opened()
        res = self.admin_post(dispute, decision="refund_reverse", message="The item never arrived.")
        self.assertEqual(res.status_code, 302, res.content[:2000])
        dispute.refresh_from_db()
        self.assertEqual(dispute.status, DisputeStatus.RESOLVED_REFUND)
        reversal = dispute.transaction.payouts.get(kind="reversal")
        self.assertEqual((reversal.status, reversal.recipient), ("success", self.buyer))
        wallet = self.client_for(self.buyer).get("/api/wallet/").json()
        self.assertEqual(wallet["available"], "0.00")  # it went back to M-Pesa, not left in the wallet

    def test_only_superusers_can_open_the_admin(self):
        from django.test import Client
        client = Client()
        self.staff.is_superuser = False
        self.staff.save()
        client.force_login(self.staff)
        self.assertEqual(client.get("/admin/").status_code, 302)
        self.staff.is_superuser = True
        self.staff.save()
        self.assertEqual(client.get("/admin/").status_code, 200)
