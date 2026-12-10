"""Personal links: a seller or agent shares /pay/<code>; buyers start deals from it."""
from rest_framework.test import APIClient

from apps.notifications.models import Notification
from apps.transactions.models import Transaction
from apps.transactions.tests.test_transactions import DEAL, DealTestCase


class ShareLinkTests(DealTestCase):
    def my_link(self, user):
        return self.client_for(user).get("/api/share/me/")

    def code(self, user):
        return self.my_link(user).json()["code"]

    def start(self, buyer, owner, **overrides):
        return self.client_for(buyer).post(f"/api/share/{self.code(owner)}/deals/", {**DEAL, **overrides}, format="json")

    def test_sellers_and_agents_get_one_stable_link(self):
        first = self.my_link(self.seller).json()
        self.assertIn(f"/pay/{first['code']}", first["url"])
        self.assertEqual(self.my_link(self.seller).json()["code"], first["code"])
        self.assertEqual(self.my_link(self.make_user("agent")).status_code, 200)
        self.assertEqual(first["kind"], "deal")

    def test_public_page_shows_name_but_nothing_private(self):
        res = APIClient().get(f"/api/share/{self.code(self.seller)}/")
        self.assertEqual(res.status_code, 200)
        profile = res.json()["profile"]
        self.assertEqual(profile["name"], self.seller.get_full_name())
        self.assertEqual(profile["completed_deals"], 0)
        self.assertNotIn(self.seller.email, str(res.json()))
        self.assertNotIn(self.seller.phone_number, str(res.json()))
        self.assertEqual(APIClient().get("/api/share/nope1234/").status_code, 404)

    def test_buyer_starts_deal_and_seller_accepts_from_the_deal_page(self):
        res = self.start(self.buyer, self.seller)
        self.assertEqual(res.status_code, 201, res.content)
        data = res.json()
        self.assertEqual((data["status"], data["my_role"]), ("pending_acceptance", "buyer"))
        self.assertEqual(data["invite_links"], [])  # it goes straight to the seller
        self.assertTrue(Notification.objects.filter(user=self.seller, title__startswith="New deal from").exists())

        seller_view = self.client_for(self.seller).get(f"/api/transactions/{data['reference']}/").json()
        self.assertEqual(seller_view["my_role"], "seller")
        token = seller_view["respond_token"]
        self.assertTrue(token)
        self.assertEqual(self.client_for(self.seller).get("/api/transactions/summary/").json()["awaiting_you"], 1)

        accepted = self.client_for(self.seller).post(f"/api/transactions/invite/{token}/accept/").json()
        self.assertEqual(accepted["status"], "awaiting_payment")
        self.assertEqual(accepted["seller"]["name"], self.seller.get_full_name())

    def test_only_the_chosen_seller_can_accept(self):
        ref = self.start(self.buyer, self.seller).json()["reference"]
        token = Transaction.objects.get(reference=ref).invite_token
        res = self.client_for(self.make_user("seller")).post(f"/api/transactions/invite/{token}/accept/")
        self.assertEqual(res.status_code, 400)
        self.assertIn("different seller", res.json()["detail"])

    def test_agent_link_puts_buyer_on_an_agent_deal(self):
        agent = self.make_user("agent")
        data = self.start(self.buyer, agent).json()
        deal = Transaction.objects.get(reference=data["reference"])
        self.assertEqual((deal.creator_side, deal.created_by, deal.buyer), ("agent", agent, self.buyer))
        agent_view = self.client_for(agent).get(f"/api/transactions/{deal.reference}/").json()
        self.assertEqual([link["side"] for link in agent_view["invite_links"]], ["seller"])

    def test_only_buyers_start_deals_from_a_link(self):
        res = self.start(self.make_user("seller"), self.seller)
        self.assertEqual(res.status_code, 400)
        self.assertIn("Only buyer accounts", res.json()["detail"])
        self.assertEqual(APIClient().post(f"/api/share/{self.code(self.seller)}/deals/", DEAL).status_code, 403)

    def test_link_preview(self):
        from django.test import RequestFactory

        from config.views import link_preview

        title, _ = link_preview(RequestFactory().get(f"/pay/{self.code(self.seller)}"))
        self.assertEqual(title, f"Deal safely with {self.seller.get_full_name()} · SafeDeal")


class InviteLinkTests(DealTestCase):
    """Buyers share an invite link (/join/<code>) with friends."""

    def test_buyer_gets_an_invite_link(self):
        data = self.client_for(self.buyer).get("/api/share/me/").json()
        self.assertEqual(data["kind"], "invite")
        self.assertIn(f"/join/{data['code']}", data["url"])
        self.assertEqual(data["friends_joined"], 0)
        public = APIClient().get(f"/api/share/{data['code']}/").json()
        self.assertEqual((public["kind"], public["profile"]["name"]), ("invite", self.buyer.get_full_name()))

    def test_buyers_link_cannot_start_a_deal(self):
        code = self.client_for(self.buyer).get("/api/share/me/").json()["code"]
        res = self.client_for(self.make_user("buyer")).post(f"/api/share/{code}/deals/", DEAL, format="json")
        self.assertEqual(res.status_code, 404)

    def test_signing_up_from_a_link_counts_as_a_referral(self):
        from django.core import mail

        code = self.client_for(self.buyer).get("/api/share/me/").json()["code"]
        res = APIClient().post("/api/auth/register/", {
            "first_name": "Faith", "last_name": "Wambui", "email": "faith@example.com",
            "phone_number": "0711222999", "role": "buyer", "password": "Strong-Pass-12345",
            "password_confirm": "Strong-Pass-12345", "referral_code": code,
        }, format="json")
        self.assertEqual(res.status_code, 201, res.content)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(self.client_for(self.buyer).get("/api/share/me/").json()["friends_joined"], 1)

    def test_join_link_preview(self):
        from django.test import RequestFactory

        from config.views import link_preview

        code = self.client_for(self.buyer).get("/api/share/me/").json()["code"]
        title, _ = link_preview(RequestFactory().get(f"/join/{code}"))
        self.assertEqual(title, f"{self.buyer.get_full_name()} invited you to SafeDeal")
