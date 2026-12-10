"""Apply every deal deadline that has passed.

  not accepted in time      -> cancelled
  not paid in time          -> cancelled
  not dispatched in time    -> buyer refunded
  inspection time over      -> seller paid

Deals are also moved on whenever someone opens them, so this is only a
sweep for deals nobody looks at. Safe to run any time, e.g. every 15
minutes from a cron job or a scheduled task on the host.
"""
from django.core.management.base import BaseCommand

from apps.transactions.services import process_overdue_deals


class Command(BaseCommand):
    help = "Apply passed deal deadlines (expiry, refund for no dispatch, release after inspection)."

    def handle(self, *args, **options):
        count = process_overdue_deals()
        self.stdout.write(f"process_deadlines: {count} deal(s) moved on.")
