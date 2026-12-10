"""Deals paid before the wallet ledger existed: record their buyer's payment
as received and protected, so the ledger knows the money is held. Deals
already settled before the ledger existed were paid out to M-Pesa directly
at the time and are left as they were."""
from django.db import migrations
from django.db.models import Q

HOLDING = ["payment_secured", "awaiting_dispatch", "shipped", "delivered", "awaiting_confirmation", "disputed"]


def backfill(apps, schema_editor):
    Transaction = apps.get_model("transactions", "Transaction")
    Payment = apps.get_model("payments", "Payment")
    Journal = apps.get_model("wallet", "Journal")
    LedgerEntry = apps.get_model("wallet", "LedgerEntry")
    for deal in Transaction.objects.filter(status__in=HOLDING):
        if LedgerEntry.objects.filter(transaction=deal, account="escrow").exists():
            continue
        payment = Payment.objects.filter(transaction=deal, status="success").order_by("created_at").first()
        if payment is None:
            continue
        amount = payment.amount
        received = Journal.objects.create(kind="payment_received", transaction=deal, payment=payment,
                                          memo="Recorded when the wallet ledger was introduced.")
        LedgerEntry.objects.bulk_create([
            LedgerEntry(journal=received, account="mpesa", amount=-amount),
            LedgerEntry(journal=received, account="incoming", user_id=payment.payer_id, transaction=deal, amount=amount),
        ])
        protected = Journal.objects.create(kind="funds_protected", transaction=deal, payment=payment,
                                           memo="Recorded when the wallet ledger was introduced.")
        LedgerEntry.objects.bulk_create([
            LedgerEntry(journal=protected, account="incoming", user_id=payment.payer_id, transaction=deal, amount=-amount),
            LedgerEntry(journal=protected, account="escrow", user_id=payment.payer_id, transaction=deal, amount=amount),
        ])


class Migration(migrations.Migration):
    dependencies = [
        ("wallet", "0001_initial"),
        ("transactions", "0005_release_pending"),
        ("payments", "0002_wallet_payouts"),
    ]

    operations = [migrations.RunPython(backfill, migrations.RunPython.noop)]
