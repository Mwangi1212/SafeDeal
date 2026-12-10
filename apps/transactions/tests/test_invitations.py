"""The buyer-to-seller invitation workflow: Seller Details, the invitation
email, who may accept, decline and expiry, and cancellation emails."""
from datetime import timedelta
from decimal import Decimal

from django.core import mail
from django.core.management import call_command
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.notifications import emails
from apps.notifications.models import EmailLog, Notification
from apps.transactions.models import SellerInvitation, Transaction
from apps.transactions.tests.test_transactions import DEAL, DealTestCase

SELLER = {"seller_name": "Akinyi Otieno", "seller_email": "Akinyi@Example.com", "seller_phone": "0711 222 333"}


class InvitationWorkflowTests(DealTestCase):
    def setUp(self):
        super().setUp()
        self.buyer_client = self.client_for(self.buyer)

    def start(self, **overrides):
        with self.captureOnCommitCallbacks(execute=True):
            res = self.buyer_client.post("/api/transactions/", {**DEAL, **SELLER, **overrides}, format="json")
        return res

    def invited_seller(self, email="akinyi@example.com"):
        return User.objects.create_user(email, "Strong-Pass-12345", first_name="Akinyi", last_name="Otieno",
                                        role="seller", phone_number="+254700999111", email_verified=True)

    def accept(self, user, ref):
        token = Transaction.objects.get(reference=ref).invite_token
        with self.captureOnCommitCallbacks(execute=True):
            return self.client_for(user).post(f"/api/transactions/invite/{token}/accept/")

    # --- Creating ---------------------------------------------------------------

    def test_buyer_creates_deal_and_the_seller_is_emailed(self):
        res = self.start()
        self.assertEqual(res.status_code, 201, res.content)
        data = res.json()
        invitation = SellerInvitation.objects.get(transaction__reference=data["reference"])
        self.assertEqual((invitation.name, invitation.email, invitation.phone_number),
                         ("Akinyi Otieno", "akinyi@example.com", "+254711222333"))
        self.assertIsNotNone(invitation.emailed_at)
        self.assertEqual(len(mail.outbox), 1)
        message = mail.outbox[0]
        self.assertEqual(message.to, ["akinyi@example.com"])
        self.assertIn("invited you to a protected deal", message.subject)
        self.assertIn(f"/deal/{invitation.transaction.invite_token}", message.body)
        self.assertIn(data["reference"], message.body)
        self.assertEqual(len(message.alternatives), 1)  # an HTML version too
        # The buyer sees the invitation and its status; the timeline records it.
        self.assertEqual(data["seller_invitation"]["status"], "pending")
        self.assertEqual([e["action"] for e in data["timeline"]], ["created", "invited"])

    def test_buyer_always_pays_the_fee(self):
        data = self.start(fee_payer="seller").json()  # an old client asking for the seller to pay
        self.assertEqual(data["fee_payer"], "buyer")
        self.assertEqual(data["fee_percent"], "0.50")
        self.assertEqual((data["fees"]["fee"], data["fees"]["buyer_pays"], data["fees"]["seller_receives"]),
                         ("225.00", "45225.00", "45000.00"))

    def test_seller_details_are_required_and_checked(self):
        self.assertEqual(self.start(seller_email="").status_code, 400)
        self.assertEqual(self.start(seller_name="").status_code, 400)
        res = self.start(seller_email="not-an-email")
        self.assertIn("seller's email", res.json()["detail"])
        res = self.start(seller_email=self.buyer.email)
        self.assertIn("your own email", res.json()["detail"])
        self.assertFalse(Transaction.objects.exists())
        self.assertEqual(len(mail.outbox), 0)

    def test_phone_is_optional(self):
        self.assertEqual(self.start(seller_phone="").status_code, 201)

    # --- Accepting ---------------------------------------------------------------

    def test_invited_seller_accepts_and_both_see_the_deal(self):
        ref = self.start().json()["reference"]
        seller = self.invited_seller()
        res = self.accept(seller, ref)
        self.assertEqual(res.status_code, 200, res.content)
        self.assertEqual(res.json()["status"], "awaiting_payment")
        buyer_view = self.buyer_client.get(f"/api/transactions/{ref}/").json()
        self.assertEqual(buyer_view["seller_invitation"]["status"], "accepted")
        self.assertEqual(buyer_view["seller"]["name"], "Akinyi Otieno")
        self.assertEqual(self.client_for(seller).get(f"/api/transactions/{ref}/").status_code, 200)

    def test_only_the_invited_email_can_accept(self):
        ref = self.start().json()["reference"]
        impostor = self.make_user("seller")
        res = self.accept(impostor, ref)
        self.assertEqual(res.status_code, 400)
        self.assertIn("was sent to a•••@example.com", res.json()["detail"])
        preview = self.client_for(impostor).get(
            f"/api/transactions/invite/{Transaction.objects.get(reference=ref).invite_token}/").json()
        self.assertFalse(preview["can_respond"])

    def test_invitation_can_be_accepted_only_once(self):
        ref = self.start().json()["reference"]
        seller = self.invited_seller()
        self.accept(seller, ref)
        self.assertEqual(self.accept(seller, ref).status_code, 400)

    def test_existing_seller_sees_the_deal_straight_away(self):
        seller = self.invited_seller()
        ref = self.start().json()["reference"]
        deal = Transaction.objects.get(reference=ref)
        self.assertEqual(deal.invited_user, seller)
        self.assertTrue(Notification.objects.filter(user=seller, title__startswith="New deal from").exists())
        view = self.client_for(seller).get(f"/api/transactions/{ref}/").json()
        self.assertEqual(view["my_role"], "seller")
        self.assertTrue(view["respond_token"])
        self.assertEqual(User.objects.filter(email__iexact="akinyi@example.com").count(), 1)  # no duplicate account

    # --- Declining, expiry and cancellation emails ------------------------------------

    def test_decline_emails_both_sides_once(self):
        ref = self.start().json()["reference"]
        seller = self.invited_seller()
        token = Transaction.objects.get(reference=ref).invite_token
        mail.outbox.clear()
        with self.captureOnCommitCallbacks(execute=True):
            self.client_for(seller).post(f"/api/transactions/invite/{token}/decline/", {"reason": "Sold already"},
                                         format="json")
        self.assertEqual(sorted(m.to[0] for m in mail.outbox), sorted([self.buyer.email, "akinyi@example.com"]))
        self.assertTrue(all(ref in m.subject and "cancelled" in m.subject for m in mail.outbox))
        self.assertIn("Sold already", mail.outbox[0].body)
        self.assertEqual(self.buyer_client.get(f"/api/transactions/{ref}/").json()["seller_invitation"]["status"],
                         "declined")
        # Running the email step again (e.g. another status update) sends nothing new.
        emails.send_cancellation(Transaction.objects.get(reference=ref).pk)
        self.assertEqual(len(mail.outbox), 2)
        self.assertEqual(EmailLog.objects.filter(kind="deal_cancelled").count(), 2)

    def test_buyer_cancelling_emails_the_invited_seller(self):
        ref = self.start().json()["reference"]
        mail.outbox.clear()
        with self.captureOnCommitCallbacks(execute=True):
            self.buyer_client.post(f"/api/transactions/{ref}/cancel/", {"reason": "Found it elsewhere"}, format="json")
        self.assertEqual(sorted(m.to[0] for m in mail.outbox), sorted([self.buyer.email, "akinyi@example.com"]))
        self.assertIn("nothing to refund", mail.outbox[0].body)

    def test_expired_invitation(self):
        ref = self.start().json()["reference"]
        Transaction.objects.filter(reference=ref).update(accept_by=timezone.now() - timedelta(minutes=1))
        mail.outbox.clear()
        # The next time anyone opens the deal, the expiry is applied and emailed.
        with self.captureOnCommitCallbacks(execute=True):
            data = self.buyer_client.get(f"/api/transactions/{ref}/").json()
        self.assertEqual((data["status"], data["seller_invitation"]["status"]), ("cancelled", "expired"))
        self.assertEqual(len(mail.outbox), 2)
        res = self.accept(self.invited_seller(), ref)
        self.assertEqual(res.status_code, 400)

    def test_deadline_sweep_expires_and_emails(self):
        ref = self.start().json()["reference"]
        Transaction.objects.filter(reference=ref).update(accept_by=timezone.now() - timedelta(minutes=1))
        mail.outbox.clear()
        with self.captureOnCommitCallbacks(execute=True):
            call_command("process_deadlines", stdout=open("/dev/null", "w"))
        self.assertEqual(Transaction.objects.get(reference=ref).status, "cancelled")
        self.assertEqual(len(mail.outbox), 2)

    def test_rolled_back_change_sends_no_email(self):
        # A failed creation (bad price) must not email anyone.
        self.start(amount="5")
        self.assertEqual(len(mail.outbox), 0)

    # --- Access ---------------------------------------------------------------------

    def test_strangers_cannot_see_the_deal(self):
        ref = self.start().json()["reference"]
        stranger = self.make_user("buyer")
        self.assertEqual(self.client_for(stranger).get(f"/api/transactions/{ref}/").status_code, 404)
        token = Transaction.objects.get(reference=ref).invite_token
        self.assertEqual(APIClient().get(f"/api/transactions/invite/{token}/").status_code, 403)  # sign-in needed
        page = APIClient().get(f"/deal/{token}")
        self.assertNotContains(page, DEAL["title"], status_code=page.status_code)

    def test_sellers_and_agents_create_deals_without_seller_details(self):
        self.assertEqual(self.create(self.seller).status_code, 201)
        self.assertEqual(self.create(self.make_user("agent")).status_code, 201)
        self.assertEqual(Decimal(Transaction.objects.first().fee_percent), Decimal("0.5"))


class SellerWithoutAccountTests(DealTestCase):
    """A seller who gets the invitation by email but isn't on SafeDeal yet
    (no phone number is needed for the invitation)."""

    def setUp(self):
        super().setUp()
        with self.captureOnCommitCallbacks(execute=True):
            res = self.client_for(self.buyer).post("/api/transactions/", {
                **DEAL, "seller_name": "Brian Mutua", "seller_email": "brian@example.com",
            }, format="json")
        self.assertEqual(res.status_code, 201, res.content)
        self.deal = Transaction.objects.get(reference=res.json()["reference"])

    def test_signed_out_preview_shows_the_deal_but_no_contact_details(self):
        res = APIClient().get(f"/api/transactions/invite/{self.deal.invite_token}/preview/")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["invited_side"], "seller")
        self.assertEqual(data["invitee_first_name"], "Brian")
        self.assertEqual(data["title"], DEAL["title"])
        self.assertTrue(data["is_open"])
        self.assertFalse(data["has_account"])
        self.assertNotIn("brian@example.com", res.content.decode())
        self.assertNotIn(self.buyer.email, res.content.decode())
        self.assertEqual(APIClient().get("/api/transactions/invite/not-a-token/preview/").status_code, 404)

    def test_signing_up_with_the_invited_email_links_the_deal(self):
        seller = User.objects.create_user("Brian@Example.com", "Strong-Pass-12345", first_name="Brian",
                                          last_name="Mutua", role="seller", phone_number="+254700111222")
        from apps.transactions.services import link_seller_invitations

        self.assertEqual(link_seller_invitations(seller), 0)  # email not confirmed yet: nothing
        seller.email_verified = True
        seller.save()
        self.assertEqual(link_seller_invitations(seller), 1)
        deals = self.client_for(seller).get("/api/transactions/").json()["results"]
        self.assertEqual([d["reference"] for d in deals], [self.deal.reference])
        self.assertTrue(Notification.objects.filter(user=seller, title__startswith="New deal").exists())
        res = self.client_for(seller).post(f"/api/transactions/invite/{self.deal.invite_token}/accept/")
        self.assertEqual(res.status_code, 200, res.content)

    def test_someone_else_cannot_claim_it(self):
        other = User.objects.create_user("someone@example.com", "Strong-Pass-12345", first_name="Some",
                                         last_name="One", role="seller", phone_number="+254700111333",
                                         email_verified=True)
        from apps.transactions.services import link_seller_invitations

        self.assertEqual(link_seller_invitations(other), 0)
        res = self.client_for(other).post(f"/api/transactions/invite/{self.deal.invite_token}/accept/")
        self.assertEqual(res.status_code, 400)
