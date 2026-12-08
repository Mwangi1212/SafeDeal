"""Close deals whose acceptance or payment deadline has passed.

Deals are also closed whenever someone opens them, so this is only a sweep
for deals nobody looks at. Safe to run any time (e.g. from a cron job).
"""
from django.core.management.base import BaseCommand

from apps.transactions.services import expire_overdue_deals


class Command(BaseCommand):
    help = "Cancel deals that are past their acceptance or payment deadline."

    def handle(self, *args, **options):
        count = expire_overdue_deals()
        self.stdout.write(f"expire_transactions: closed {count} overdue deal(s).")
