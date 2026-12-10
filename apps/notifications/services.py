"""The one way to send a notification. Called from the business-rule layers
(transactions, payments, disputes) inside their database transaction, so if the
action is rolled back the notification disappears with it."""
from django.utils import timezone

from .models import Notification

Kind = Notification.Kind


def notify(user, kind, title, body="", link=""):
    """Notify one person. `user` may be None (e.g. a side nobody has joined
    yet): then nothing is sent."""
    if user is None:
        return None
    if link and not link.startswith("/"):
        raise ValueError("Notification links must be paths inside SafeDeal.")
    return Notification.objects.create(
        user=user, kind=kind, title=title[:140], body=body[:500], link=link[:200],
    )


def notify_many(users, kind, title, body="", link="", exclude=None):
    """Notify several people once each, skipping None and `exclude` (usually
    the person who did the action: they don't need telling)."""
    seen = set()
    for user in users:
        if user is None or user.pk in seen or (exclude is not None and user.pk == exclude.pk):
            continue
        seen.add(user.pk)
        notify(user, kind, title, body, link)


def unread_count(user):
    return Notification.objects.filter(user=user, read_at__isnull=True).count()


def mark_read(user, notification_id):
    return Notification.objects.filter(user=user, pk=notification_id, read_at__isnull=True).update(
        read_at=timezone.now(),
    )


def mark_all_read(user):
    return Notification.objects.filter(user=user, read_at__isnull=True).update(read_at=timezone.now())
