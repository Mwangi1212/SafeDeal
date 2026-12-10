from datetime import timedelta
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.transactions import services
from apps.transactions.models import Transaction, TransactionEvent, fee_breakdown

DEAL = {
    "title": "iPhone 13, 128 GB",
    "description": "Used, no scratches, original box and charger.",
    "amount": "45000",
    "fee_payer": "buyer",
    "dispatch_days": 3,
}


# Test mode (simulated payments) whatever the local .env says.
@override_settings(MPESA_CONSUMER_KEY="", MPESA_B2C_SHORTCODE="")
class DealTestCase(TestCase):
    _n = 0

    def make_user(self, role):
        DealTestCase._n += 1
        n = DealTestCase._n
        return User.objects.create_user(
            f"{role}{n}@example.com", "Strong-Pass-12345", first_name=role.title(), last_name=f"N{n}",
            role=role, phone_number=f"+2547000{n:05d}", email_verified=True,
        )

    def client_for(self, user):
        client = APIClient()
        client.force_authenticate(user)
        return client

    def setUp(self):
        self.seller = self.make_user("seller")
        self.buyer = self.make_user("buyer")

    def create(self, user=None, **overrides):
        user = user or self.seller
        data = {**DEAL, **overrides}
        if user.role == "buyer":  # buyers name the seller they invite (Seller Details)
            data = {"seller_name": "Brian Seller", "seller_email": "invited-seller@example.com", **data}
        return self.client_for(user).post("/api/transactions/", data, format="json")

    def token(self, reference):
        return Transaction.objects.get(reference=reference).invite_token

    def accepted_deal(self):
        """A seller's deal, accepted by the buyer: awaiting payment."""
        ref = self.create().json()["reference"]
        self.client_for(self.buyer).post(f"/api/transactions/invite/{self.token(ref)}/accept/")
        return ref

    def pay(self, ref):
        """Pay in test mode: start the payment, then approve it."""
        client = self.client_for(self.buyer)
        payment = client.post(f"/api/transactions/{ref}/pay/", {"phone_number": "0712345678"}, format="json")
        assert payment.status_code == 201, payment.content
        return client.post(f"/api/payments/{payment.json()['id']}/simulate/", {"approve": True}, format="json")

    def paid_deal(self):
        ref = self.accepted_deal()
        self.pay(ref)
        return ref


class FeeTests(TestCase):
    def test_fee_breakdown(self):
        f = fee_breakdown(Decimal("1000"), Decimal("2.5"), "buyer")
        self.assertEqual((f["fee"], f["buyer_pays"], f["seller_receives"]), (Decimal("25"), Decimal("1025"), Decimal("1000")))
        f = fee_breakdown(Decimal("1000"), Decimal("2.5"), "seller")
        self.assertEqual((f["buyer_pays"], f["seller_receives"]), (Decimal("1000"), Decimal("975")))
        # Whole shillings only (M-Pesa has no cents): 2.5% of 2499 = 62.475 -> 62 -> 31 + 31.
        f = fee_breakdown(Decimal("2499"), Decimal("2.5"), "split")
        self.assertEqual((f["fee"], f["buyer_fee"], f["seller_fee"]), (Decimal("62"), Decimal("31"), Decimal("31")))
        f = fee_breakdown(Decimal("2700"), Decimal("2.5"), "split")  # 67.5 -> 68 -> 34 + 34
        self.assertEqual(f["buyer_fee"] + f["seller_fee"], f["fee"])


class CreateTests(DealTestCase):
    def test_seller_creates_deal(self):
        res = self.create()
        self.assertEqual(res.status_code, 201, res.content)
        data = res.json()
        self.assertTrue(data["reference"].startswith("SD-"))
        self.assertEqual(data["status"], "pending_acceptance")
        self.assertEqual(data["my_side"], "seller")
        self.assertEqual(data["fees"]["fee"], "225.00")
        self.assertEqual(data["fees"]["buyer_pays"], "45225.00")
        self.assertEqual([link["side"] for link in data["invite_links"]], ["buyer"])
        self.assertIn("/deal/", data["invite_links"][0]["url"])
        self.assertIsNone(data["buyer"])
        self.assertEqual([e["action"] for e in data["timeline"]], ["created"])

    def test_buyer_can_create_too(self):
        res = self.create(self.buyer)
        self.assertEqual(res.status_code, 201)
        self.assertEqual(res.json()["my_side"], "buyer")

    def test_account_without_role_cannot_create(self):
        user = self.make_user("buyer")
        User.objects.filter(pk=user.pk).update(role="")
        user.refresh_from_db()
        with self.assertRaises(services.DealError):
            services.create_deal(user, **{**DEAL, "amount": "500"})

    def test_whole_shillings_only(self):
        res = self.create(amount="1500.50")
        self.assertEqual(res.status_code, 400)
        self.assertIn("whole shillings", str(res.json()))

    def test_amount_limits(self):
        self.assertEqual(self.create(amount="99").status_code, 400)
        self.assertEqual(self.create(amount="1000001").status_code, 400)
        self.assertEqual(self.create(amount="100").status_code, 201)

    def test_dispatch_days_limits(self):
        self.assertEqual(self.create(dispatch_days=0).status_code, 400)
        self.assertEqual(self.create(dispatch_days=15).status_code, 400)

    @override_settings(TRANSACTION_FEE_PERCENT=Decimal("5"))
    def test_fee_percent_is_stored_on_the_deal(self):
        ref = self.create().json()["reference"]
        with self.settings(TRANSACTION_FEE_PERCENT=Decimal("1")):
            deal = Transaction.objects.get(reference=ref)
            self.assertEqual(deal.fees()["fee"], Decimal("2250"))


class InvitationTests(DealTestCase):
    def setUp(self):
        super().setUp()
        self.ref = self.create().json()["reference"]
        self.url = f"/api/transactions/invite/{self.token(self.ref)}/"

    def test_preview_shows_terms_but_no_contact_details(self):
        data = self.client_for(self.buyer).get(self.url).json()
        self.assertEqual(data["invited_side"], "buyer")
        self.assertTrue(data["can_respond"])
        self.assertEqual(data["created_by"]["name"], self.seller.get_full_name())
        self.assertNotIn(self.seller.email, str(data))
        self.assertNotIn(self.seller.phone_number, str(data))

    def test_buyer_accepts(self):
        res = self.client_for(self.buyer).post(self.url + "accept/")
        self.assertEqual(res.status_code, 200, res.content)
        data = res.json()
        self.assertEqual(data["status"], "awaiting_payment")
        self.assertEqual(data["my_side"], "buyer")
        self.assertIsNotNone(data["pay_by"])
        self.assertEqual(data["invite_links"], [])
        self.assertEqual([e["action"] for e in data["timeline"]], ["created", "accepted"])
        # Both parties now see the deal; nobody else does.
        self.assertEqual(self.client_for(self.seller).get(f"/api/transactions/{self.ref}/").status_code, 200)
        other = self.make_user("buyer")
        self.assertEqual(self.client_for(other).get(f"/api/transactions/{self.ref}/").status_code, 404)

    def test_link_cannot_be_used_twice(self):
        self.client_for(self.buyer).post(self.url + "accept/")
        res = self.client_for(self.make_user("buyer")).post(self.url + "accept/")
        self.assertEqual(res.status_code, 400)
        self.assertEqual(Transaction.objects.get(reference=self.ref).buyer, self.buyer)

    def test_creator_cannot_accept_own_deal(self):
        res = self.client_for(self.seller).post(self.url + "accept/")
        self.assertEqual(res.status_code, 400)

    def test_same_role_cannot_accept(self):
        res = self.client_for(self.make_user("seller")).post(self.url + "accept/")
        self.assertEqual(res.status_code, 400)
        self.assertIn("link is for the buyer", res.json()["detail"])

    def test_agent_cannot_take_a_side(self):
        res = self.client_for(self.make_user("agent")).post(self.url + "accept/")
        self.assertEqual(res.status_code, 400)

    def test_decline_closes_deal(self):
        res = self.client_for(self.buyer).post(self.url + "decline/", {"reason": "Found it cheaper"}, format="json")
        self.assertEqual(res.status_code, 200)
        deal = Transaction.objects.get(reference=self.ref)
        self.assertEqual(deal.status, "cancelled")
        self.assertIn("Found it cheaper", deal.events.last().note)

    def test_expired_invitation(self):
        Transaction.objects.filter(reference=self.ref).update(accept_by=timezone.now() - timedelta(minutes=1))
        res = self.client_for(self.buyer).post(self.url + "accept/")
        self.assertEqual(res.status_code, 400)
        self.assertIn("no longer open", res.json()["detail"])
        deal = Transaction.objects.get(reference=self.ref)
        self.assertEqual(deal.status, "cancelled")  # the expiry is kept, not rolled back
        self.assertEqual(deal.events.last().action, "expired")

    def test_unknown_token_is_404(self):
        self.assertEqual(self.client_for(self.buyer).get("/api/transactions/invite/nope/").status_code, 404)

    def test_requires_sign_in(self):
        self.assertEqual(APIClient().get(self.url).status_code, 403)


class CancelAndExpiryTests(DealTestCase):
    def setUp(self):
        super().setUp()
        self.ref = self.create().json()["reference"]
        self.token_url = f"/api/transactions/invite/{self.token(self.ref)}/"

    def cancel(self, user):
        return self.client_for(user).post(f"/api/transactions/{self.ref}/cancel/", {"reason": "Changed my mind"}, format="json")

    def test_creator_cancels_before_acceptance(self):
        self.assertEqual(self.cancel(self.seller).status_code, 200)
        self.assertEqual(Transaction.objects.get(reference=self.ref).status, "cancelled")

    def test_either_party_cancels_while_awaiting_payment(self):
        self.client_for(self.buyer).post(self.token_url + "accept/")
        res = self.cancel(self.buyer)
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["status"], "cancelled")

    def test_cannot_cancel_twice(self):
        self.cancel(self.seller)
        self.assertEqual(self.cancel(self.seller).status_code, 400)

    def test_payment_deadline_expires_on_read(self):
        self.client_for(self.buyer).post(self.token_url + "accept/")
        Transaction.objects.filter(reference=self.ref).update(pay_by=timezone.now() - timedelta(seconds=1))
        data = self.client_for(self.seller).get(f"/api/transactions/{self.ref}/").json()
        self.assertEqual(data["status"], "cancelled")
        self.assertIn("Payment was not made in time", data["close_reason"])

    def test_expire_command(self):
        Transaction.objects.filter(reference=self.ref).update(accept_by=timezone.now() - timedelta(seconds=1))
        call_command("process_deadlines", stdout=open("/dev/null", "w"))
        self.assertEqual(Transaction.objects.get(reference=self.ref).status, "cancelled")


class ListAndAuditTests(DealTestCase):
    def test_list_only_my_deals_and_filter(self):
        mine = self.create().json()["reference"]
        self.create(self.make_user("seller"))  # someone else's
        cancelled = self.create().json()["reference"]
        self.client_for(self.seller).post(f"/api/transactions/{cancelled}/cancel/")
        client = self.client_for(self.seller)
        refs = [d["reference"] for d in client.get("/api/transactions/").json()["results"]]
        self.assertEqual(set(refs), {mine, cancelled})
        self.assertEqual([d["reference"] for d in client.get("/api/transactions/?status=open").json()["results"]], [mine])
        self.assertEqual([d["reference"] for d in client.get("/api/transactions/?status=closed").json()["results"]], [cancelled])

    def test_events_are_add_only(self):
        self.create()
        event = TransactionEvent.objects.first()
        with self.assertRaises(ValidationError):
            event.note = "edited"
            event.save()
        with self.assertRaises(ValidationError):
            event.delete()

    def test_rules_endpoint(self):
        data = self.client_for(self.buyer).get("/api/transactions/rules/").json()
        self.assertEqual(data["accept_hours"], 72)
        self.assertEqual(data["pay_hours"], 48)
        self.assertEqual(data["inspection_hours"], 48)
        self.assertEqual(data["payment_mode"], "simulated")  # no M-Pesa keys in tests

    def test_summary_counts(self):
        ref = self.create().json()["reference"]
        self.create()
        token = Transaction.objects.get(reference=ref).invite_token
        self.client_for(self.buyer).post(f"/api/transactions/invite/{token}/accept/")
        self.assertEqual(
            self.client_for(self.buyer).get("/api/transactions/summary/").json(),
            {"active": 1, "awaiting_you": 1, "completed": 0, "disputed": 0},
        )
        self.assertEqual(self.client_for(self.seller).get("/api/transactions/summary/").json()["active"], 2)


class AgentDealTests(DealTestCase):
    """An agent arranges a deal; the buyer and the seller each accept with their own link."""

    def setUp(self):
        super().setUp()
        self.agent = self.make_user("agent")
        res = self.create(self.agent)
        self.assertEqual(res.status_code, 201, res.content)
        self.data = res.json()
        self.deal = Transaction.objects.get(reference=self.data["reference"])

    def accept(self, user, token):
        return self.client_for(user).post(f"/api/transactions/invite/{token}/accept/")

    def test_agent_gets_two_links(self):
        self.assertEqual([link["side"] for link in self.data["invite_links"]], ["buyer", "seller"])
        self.assertEqual(self.data["my_role"], "agent")
        self.assertIsNone(self.data["my_side"])
        self.assertIsNone(self.data["buyer"])
        self.assertIsNone(self.data["seller"])
        self.assertNotEqual(self.deal.invite_token, self.deal.seller_invite_token)

    def test_both_sides_must_accept(self):
        res = self.accept(self.seller, self.deal.seller_invite_token)
        self.assertEqual(res.status_code, 200, res.content)
        self.assertEqual(res.json()["status"], "pending_acceptance")
        # The agent now only needs to send the buyer's link.
        agent_view = self.client_for(self.agent).get(f"/api/transactions/{self.deal.reference}/").json()
        self.assertEqual([link["side"] for link in agent_view["invite_links"]], ["buyer"])

        res = self.accept(self.buyer, self.deal.invite_token)
        self.assertEqual(res.json()["status"], "awaiting_payment")
        self.assertEqual(res.json()["agent"]["name"], self.agent.get_full_name())

    def test_links_go_to_the_right_side(self):
        # A buyer can't use the seller's link.
        res = self.accept(self.buyer, self.deal.seller_invite_token)
        self.assertEqual(res.status_code, 400)
        preview = self.client_for(self.buyer).get(f"/api/transactions/invite/{self.deal.invite_token}/").json()
        self.assertEqual(preview["invited_side"], "buyer")
        self.assertTrue(preview["can_respond"])

    def test_one_person_cannot_be_both_sides(self):
        self.accept(self.seller, self.deal.seller_invite_token)
        res = self.accept(self.seller, self.deal.invite_token)
        self.assertEqual(res.status_code, 400)

    def test_agent_can_cancel_before_payment(self):
        res = self.client_for(self.agent).post(f"/api/transactions/{self.deal.reference}/cancel/")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["status"], "cancelled")


class LinkPreviewTests(DealTestCase):
    """Pasting a deal link into WhatsApp shows the item and price (Open Graph tags)."""

    def test_invitation_link_preview(self):
        ref = self.create(title="iPhone 13 & case").json()["reference"]
        from config.views import link_preview
        from django.test import RequestFactory

        request = RequestFactory().get(f"/deal/{self.token(ref)}")
        title, description = link_preview(request)
        self.assertEqual(title, "You're invited to a protected deal on SafeDeal")
        # Nothing about the deal is public: no item, price or names.
        self.assertNotIn("iPhone", title + description)
        self.assertNotIn("45,000", title + description)
        self.assertNotIn(self.seller.first_name, title + description)

    def test_unknown_or_closed_link_gets_the_general_preview(self):
        from config.views import link_preview
        from django.test import RequestFactory

        title, _ = link_preview(RequestFactory().get("/deal/not-a-real-token"))
        self.assertIn("protected payments", title)
