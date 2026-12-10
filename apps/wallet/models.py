"""The wallet ledger: a permanent record of every money movement.

There is no "balance" field anywhere. A balance is always calculated by
adding up ledger lines, so it can only change when a ledger entry is
written by services.py, and every change is explained by the entry that
made it.

Double-entry bookkeeping
------------------------
Each Journal is one event (for example "release confirmed"). It has two or
more LedgerEntry lines that move money between accounts, and its lines
always add up to zero: money never appears or disappears, it only moves.

Accounts (the `account` field on a line):

  mpesa               money outside SafeDeal (M-Pesa). Paying in takes money
                      from here; withdrawing sends it back here.
  incoming            a payment that has arrived but is not yet allocated to
                      its deal (a clearing account; empty between events).
  escrow              a buyer's money held on one deal ("protected funds").
                      Belongs to the buyer, can't be spent or withdrawn.
  release_pending     money on its way from a deal to the seller's wallet.
  refund_pending      money on its way from a deal back to the buyer's wallet.
  available           money in a user's wallet that they may withdraw.
  withdrawal_pending  money a user asked to withdraw, not yet confirmed sent.
  fees_pending        SafeDeal's fee on a deal, until the deal is settled.
  fees                SafeDeal's earned fees.

Lines for a person's account carry `user`; lines tied to one deal carry
`transaction`. SafeDeal's own and outside accounts have no user.
"""
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


class Account(models.TextChoices):
    MPESA = "mpesa", "M-Pesa (outside SafeDeal)"
    INCOMING = "incoming", "Payment being allocated"
    ESCROW = "escrow", "Protected funds"
    RELEASE_PENDING = "release_pending", "Pending release"
    REFUND_PENDING = "refund_pending", "Pending refund"
    AVAILABLE = "available", "Available balance"
    WITHDRAWAL_PENDING = "withdrawal_pending", "Withdrawal in progress"
    FEES_PENDING = "fees_pending", "Fee awaiting settlement"
    FEES = "fees", "SafeDeal fees"


class Journal(models.Model):
    class Kind(models.TextChoices):
        PAYMENT_RECEIVED = "payment_received", "Payment received"
        FUNDS_PROTECTED = "funds_protected", "Funds protected on the deal"
        PAYMENT_FAILED = "payment_failed", "Payment failed"
        DEPOSIT_RECEIVED = "deposit_received", "Deposit from M-Pesa"
        PAID_FROM_WALLET = "paid_from_wallet", "Paid from wallet"
        LATE_PAYMENT_CREDITED = "late_payment_credited", "Late payment returned to wallet"
        RELEASE_INITIATED = "release_initiated", "Payment release initiated"
        RELEASE_CONFIRMED = "release_confirmed", "Payment release confirmed"
        FEE_CHARGED = "fee_charged", "Transaction fee"
        REFUND_INITIATED = "refund_initiated", "Refund initiated"
        REFUND_CONFIRMED = "refund_confirmed", "Refund confirmed"
        WITHDRAWAL_INITIATED = "withdrawal_initiated", "Withdrawal requested"
        WITHDRAWAL_CONFIRMED = "withdrawal_confirmed", "Withdrawal sent"
        WITHDRAWAL_FAILED = "withdrawal_failed", "Withdrawal failed, money returned"
        REVERSAL_INITIATED = "reversal_initiated", "M-Pesa payment being reversed"
        REVERSAL_CONFIRMED = "reversal_confirmed", "M-Pesa payment reversed"
        REVERSAL_FAILED = "reversal_failed", "Reversal failed, money returned"

    kind = models.CharField(max_length=24, choices=Kind.choices, db_index=True)
    transaction = models.ForeignKey(
        "transactions.Transaction", on_delete=models.PROTECT, null=True, blank=True, related_name="journals",
    )
    payment = models.ForeignKey("payments.Payment", on_delete=models.PROTECT, null=True, blank=True, related_name="+")
    payout = models.ForeignKey("payments.Payout", on_delete=models.PROTECT, null=True, blank=True, related_name="+")
    # Whose event this is, for journals with no money lines (payment failed).
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="+",
    )
    memo = models.CharField(max_length=300, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at", "-pk"]

    def __str__(self):
        return f"{self.get_kind_display()} #{self.pk}"

    def save(self, *args, **kwargs):
        if self.pk is not None:
            raise ValidationError("Ledger journals cannot be changed once written.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("Ledger journals cannot be deleted.")


class LedgerEntry(models.Model):
    journal = models.ForeignKey(Journal, on_delete=models.PROTECT, related_name="entries")
    account = models.CharField(max_length=20, choices=Account.choices, db_index=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="ledger_entries",
    )
    transaction = models.ForeignKey(
        "transactions.Transaction", on_delete=models.PROTECT, null=True, blank=True, related_name="ledger_entries",
    )
    # Positive = money into this account, negative = out of it. Whole KES.
    amount = models.DecimalField(max_digits=12, decimal_places=2)

    class Meta:
        ordering = ["pk"]
        verbose_name_plural = "ledger entries"
        indexes = [models.Index(fields=["user", "account"], name="ledger_user_account_idx")]

    def __str__(self):
        return f"{self.get_account_display()} {self.amount:+,.0f}"

    def save(self, *args, **kwargs):
        if self.pk is not None:
            raise ValidationError("Ledger entries cannot be changed once written.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("Ledger entries cannot be deleted.")
