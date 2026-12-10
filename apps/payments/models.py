"""Money moving in and out of SafeDeal's escrow account.

  Payment  the buyer pays a deal's total into SafeDeal (M-Pesa STK Push).
  Payout   money leaving a deal or a wallet: a release to the seller's
           wallet, a refund to the buyer's wallet, or a withdrawal from a
           wallet to the user's own M-Pesa number.

These record each operation with its provider and status. The amounts
themselves are booked in the wallet ledger (apps/wallet), which is where
balances come from. Rows are changed only by services, and only from
"pending" to a final status, never back.

`provider` records how the money moved:
  mpesa      real Daraja API calls (sandbox or production, see settings.MPESA_ENV)
  simulated  test mode with no M-Pesa account configured: nothing is sent
             to Safaricom and no real money moves
  manual     a withdrawal that SafeDeal staff send by hand (for example when
             B2C is not set up) and then record in the admin
  wallet     a release or refund settled inside SafeDeal, into a wallet
"""
import uuid

from django.conf import settings
from django.db import models


class Provider(models.TextChoices):
    MPESA = "mpesa", "M-Pesa"
    SIMULATED = "simulated", "Simulated (test mode)"
    MANUAL = "manual", "Sent manually by staff"
    WALLET = "wallet", "SafeDeal wallet"


class Payment(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Waiting for the buyer's PIN"
        SUCCESS = "success", "Paid"
        FAILED = "failed", "Failed"
        CANCELLED = "cancelled", "Cancelled by the buyer"

    reference = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    transaction = models.ForeignKey("transactions.Transaction", on_delete=models.PROTECT, related_name="payments")
    payer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="payments")
    phone_number = models.CharField(max_length=16)  # E.164
    amount = models.DecimalField(max_digits=12, decimal_places=2)  # whole KES
    provider = models.CharField(max_length=10, choices=Provider.choices)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING, db_index=True)

    # Safaricom's identifiers for this STK Push, and its answer.
    merchant_request_id = models.CharField(max_length=64, blank=True)
    checkout_request_id = models.CharField(max_length=64, unique=True, null=True, blank=True)
    mpesa_receipt = models.CharField(max_length=32, blank=True)
    result_code = models.IntegerField(null=True, blank=True)
    result_desc = models.CharField(max_length=255, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.transaction.reference} · KES {self.amount:,.0f} · {self.get_status_display()}"

    @property
    def is_pending(self):
        return self.status == self.Status.PENDING


class Payout(models.Model):
    class Kind(models.TextChoices):
        RELEASE = "release", "Release to seller"
        REFUND = "refund", "Refund to buyer"
        # Earlier versions sent late payments back by M-Pesa; now they go to the wallet.
        RETURN = "return", "Return of a late payment"
        WITHDRAWAL = "withdrawal", "Withdrawal to M-Pesa"

    class Status(models.TextChoices):
        PENDING = "pending", "Being sent"
        SUCCESS = "success", "Sent"
        FAILED = "failed", "Failed"

    # Our ID for the payout; sent to Safaricom as OriginatorConversationID.
    reference = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    # Empty for withdrawals, which come from a wallet, not a deal.
    transaction = models.ForeignKey(
        "transactions.Transaction", on_delete=models.PROTECT, null=True, blank=True, related_name="payouts",
    )
    kind = models.CharField(max_length=10, choices=Kind.choices)
    recipient = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="payouts")
    phone_number = models.CharField(max_length=16, blank=True)  # E.164
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    provider = models.CharField(max_length=10, choices=Provider.choices)
    status = models.CharField(max_length=8, choices=Status.choices, default=Status.PENDING, db_index=True)

    conversation_id = models.CharField(max_length=64, blank=True)
    mpesa_receipt = models.CharField(max_length=32, blank=True)
    result_code = models.IntegerField(null=True, blank=True)
    result_desc = models.CharField(max_length=255, blank=True)
    # Staff who recorded a manual payout, or retried a failed one.
    handled_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+",
    )

    created_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            # A deal's escrow is settled at most once: released or refunded.
            models.UniqueConstraint(
                fields=["transaction"],
                condition=models.Q(kind__in=["release", "refund"]) & ~models.Q(status="failed"),
                name="one_settlement_per_deal",
            ),
        ]

    def __str__(self):
        where = self.transaction.reference if self.transaction_id else self.recipient.email
        return f"{self.get_kind_display()} · {where} · KES {self.amount:,.0f}"
