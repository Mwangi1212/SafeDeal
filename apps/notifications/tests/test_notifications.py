from apps.notifications.models import Notification
from apps.notifications.services import notify
from apps.transactions.tests.test_transactions import DealTestCase


class NotificationTests(DealTestCase):
    def test_accepting_a_deal_notifies_the_creator(self):
        ref = self.create().data["reference"]
        self.client_for(self.buyer).post(f"/api/transactions/invite/{self.token(ref)}/accept/")
        note = Notification.objects.get(user=self.seller)
        self.assertIn("Deal accepted", note.title)
        self.assertEqual(note.link, f"/transactions/{ref}")
        self.assertFalse(Notification.objects.filter(user=self.buyer).exists())

    def test_cancel_notifies_the_other_side_only(self):
        ref = self.create().data["reference"]
        self.client_for(self.buyer).post(f"/api/transactions/invite/{self.token(ref)}/accept/")
        Notification.objects.all().delete()
        self.client_for(self.buyer).post(f"/api/transactions/{ref}/cancel/", {"reason": "Changed my mind"}, format="json")
        self.assertEqual(list(Notification.objects.values_list("user", flat=True)), [self.seller.pk])

    def test_list_count_and_mark_read(self):
        a = notify(self.buyer, "deal", "One")
        notify(self.buyer, "deal", "Two")
        notify(self.seller, "deal", "Not yours")
        client = self.client_for(self.buyer)
        self.assertEqual(client.get("/api/notifications/").data["count"], 2)
        self.assertEqual(client.get("/api/notifications/unread-count/").data["unread"], 2)
        self.assertEqual(client.post(f"/api/notifications/{a.pk}/read/").data["unread"], 1)
        self.assertEqual(client.get("/api/notifications/?unread=1").data["count"], 1)
        client.post("/api/notifications/read-all/")
        self.assertEqual(client.get("/api/notifications/unread-count/").data["unread"], 0)

    def test_cannot_mark_someone_elses_notification(self):
        theirs = notify(self.seller, "deal", "Seller's")
        self.client_for(self.buyer).post(f"/api/notifications/{theirs.pk}/read/")
        theirs.refresh_from_db()
        self.assertIsNone(theirs.read_at)

    def test_links_must_be_internal(self):
        with self.assertRaises(ValueError):
            notify(self.buyer, "deal", "Bad", link="https://evil.example")


class ActivityTests(DealTestCase):
    def test_history_shows_events_on_my_deals_only(self):
        ref = self.create().data["reference"]
        self.client_for(self.buyer).post(f"/api/transactions/invite/{self.token(ref)}/accept/")
        other_seller = self.make_user("seller")
        self.create(other_seller)
        res = self.client_for(self.buyer).get("/api/transactions/activity/")
        self.assertEqual(res.data["count"], 2)  # created + accepted, not the other deal
        self.assertEqual(res.data["results"][0]["action"], "accepted")  # newest first
        self.assertEqual(res.data["results"][0]["deal"]["reference"], ref)
        self.assertEqual(res.data["results"][0]["deal"]["my_side"], "buyer")
