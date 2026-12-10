"""Disputes: when the buyer or the seller says a deal went wrong.

A dispute can be opened only on a deal whose payment is secured and not yet
released (the deal status rules in apps.transactions decide which). Opening
one moves the deal to "disputed", which freezes the money until SafeDeal
staff decide: refund the buyer, or release the payment to the seller.

Both sides and staff talk in one message thread. Messages are add-only, like
every other audit trail in SafeDeal. Only services.py changes a dispute.
"""
import secrets

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models

from apps.transactions.models import REFERENCE_ALPHABET, Side


def new_dispute_reference():
    return "DP-" + "".join(secrets.choice(REFERENCE_ALPHABET) for _ in range(8))


class DisputeReason(models.TextChoices):
    NOT_RECEIVED = "not_received", "Item not received"
    NOT_AS_DESCRIBED = "not_as_described", "Item not as described"
    DAMAGED = "damaged", "Item arrived damaged"
    WRONG_ITEM = "wrong_item", "Wrong item sent"
    OTHER_PARTY_UNRESPONSIVE = "unresponsive", "The other person stopped responding"
    OTHER = "other", "Something else"


class DesiredOutcome(models.TextChoices):
    FULL_REFUND = "full_refund", "Full refund to the buyer"
    PARTIAL_REFUND = "partial_refund", "Partial refund to the buyer"
    REPLACEMENT = "replacement", "Replacement or repair"
    RELEASE_PAYMENT = "release_payment", "Release the payment to the seller"


class DisputeStatus(models.TextChoices):
    OPEN = "open", "Open"
    UNDER_REVIEW = "under_review", "Under review"
    RESOLVED_REFUND = "resolved_refund", "Resolved: buyer refunded"
    RESOLVED_RELEASE = "resolved_release", "Resolved: payment released to seller"


ACTIVE_DISPUTE_STATUSES = {DisputeStatus.OPEN, DisputeStatus.UNDER_REVIEW}


class Dispute(models.Model):
    reference = models.CharField(max_length=11, unique=True, default=new_dispute_reference, editable=False)
    # One dispute per deal: a disputed deal ends in a refund or a release.
    transaction = models.OneToOneField(
        "transactions.Transaction", on_delete=models.PROTECT, related_name="dispute",
    )
    opened_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    opened_by_side = models.CharField(max_length=6, choices=Side.choices)
    reason = models.CharField(max_length=20, choices=DisputeReason.choices)
    description = models.TextField(max_length=3000)
    desired_outcome = models.CharField(max_length=20, choices=DesiredOutcome.choices)
    # The deal status when the dispute was opened (for staff context).
    deal_status_at_opening = models.CharField(max_length=24)

    status = models.CharField(max_length=20, choices=DisputeStatus.choices, default=DisputeStatus.OPEN,
                              db_index=True)
    resolution_note = models.TextField(max_length=2000, blank=True)  # shown to both sides
    resolved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+",
    )
    resolved_at = models.DateTimeField(null=True, blank=True)
    staff_note = models.TextField(blank=True, help_text="Internal. Never shown to the buyer or seller.")

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.reference} on {self.transaction.reference}"

    @property
    def is_active(self):
        return self.status in ACTIVE_DISPUTE_STATUSES


class DisputeMessage(models.Model):
    """One message in the dispute thread. Add-only."""

    class Author(models.TextChoices):
        BUYER = "buyer", "Buyer"
        SELLER = "seller", "Seller"
        STAFF = "staff", "SafeDeal"
        SYSTEM = "system", "SafeDeal"

    dispute = models.ForeignKey(Dispute, on_delete=models.CASCADE, related_name="messages")
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+",
    )
    author_role = models.CharField(max_length=6, choices=Author.choices)
    body = models.TextField(max_length=2000)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["created_at", "pk"]

    def __str__(self):
        return f"{self.get_author_role_display()} on {self.dispute.reference}"

    def save(self, *args, **kwargs):
        if self.pk is not None:
            raise ValidationError("Dispute messages cannot be changed once written.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("Dispute messages cannot be deleted.")
