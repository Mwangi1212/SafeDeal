"""Deals between a buyer and a seller.

A deal is created by one side (buyer or seller) and shared with the other
side through a private invitation link. The other side accepts or declines.
After acceptance the terms are fixed: a change means cancelling and creating
a new deal.

Only services.py changes a deal's status, and every change writes a
TransactionEvent (who, when, from -> to, why). The frontend only displays.

Phase 2 stops at "awaiting_payment"; the later statuses are listed now so
the status rules and the frontend share one vocabulary from the start.
"""
import secrets
from decimal import ROUND_HALF_UP, Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone

# Unambiguous characters for references people read aloud (no 0/O, 1/I/L).
REFERENCE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
CENTS = Decimal("0.01")


def new_reference():
    return "SD-" + "".join(secrets.choice(REFERENCE_ALPHABET) for _ in range(8))


def new_invite_token():
    return secrets.token_urlsafe(24)


class TransactionStatus(models.TextChoices):
    PENDING_ACCEPTANCE = "pending_acceptance", "Pending acceptance"
    AWAITING_PAYMENT = "awaiting_payment", "Awaiting payment"
    PAYMENT_SECURED = "payment_secured", "Payment secured"
    AWAITING_DISPATCH = "awaiting_dispatch", "Awaiting dispatch"
    SHIPPED = "shipped", "Shipped"
    DELIVERED = "delivered", "Delivered"
    AWAITING_CONFIRMATION = "awaiting_confirmation", "Awaiting confirmation"
    COMPLETED = "completed", "Completed"
    DISPUTED = "disputed", "Disputed"
    CANCELLED = "cancelled", "Cancelled"
    REFUND_PENDING = "refund_pending", "Refund pending"
    REFUNDED = "refunded", "Refunded"


S = TransactionStatus
# Which status may follow which. services.py refuses anything else.
ALLOWED_TRANSITIONS = {
    S.PENDING_ACCEPTANCE: {S.AWAITING_PAYMENT, S.CANCELLED},
    S.AWAITING_PAYMENT: {S.PAYMENT_SECURED, S.CANCELLED},
    S.PAYMENT_SECURED: {S.AWAITING_DISPATCH, S.DISPUTED, S.REFUND_PENDING},
    S.AWAITING_DISPATCH: {S.SHIPPED, S.DISPUTED, S.REFUND_PENDING},
    S.SHIPPED: {S.DELIVERED, S.DISPUTED},
    S.DELIVERED: {S.AWAITING_CONFIRMATION, S.DISPUTED},
    S.AWAITING_CONFIRMATION: {S.COMPLETED, S.DISPUTED},
    S.DISPUTED: {S.COMPLETED, S.REFUND_PENDING},
    S.REFUND_PENDING: {S.REFUNDED},
    S.COMPLETED: set(),
    S.CANCELLED: set(),
    S.REFUNDED: set(),
}
# Statuses where a deal is still going (shown under "Active").
OPEN_STATUSES = {s for s, nxt in ALLOWED_TRANSITIONS.items() if nxt}


class Side(models.TextChoices):
    BUYER = "buyer", "Buyer"
    SELLER = "seller", "Seller"


class FeePayer(models.TextChoices):
    BUYER = "buyer", "Buyer pays"
    SELLER = "seller", "Seller pays"
    SPLIT = "split", "Split 50/50"


def fee_breakdown(amount, fee_percent, fee_payer):
    """Fee and who pays what, in KES rounded to cents. Used for the live
    quote on the create form and stored on the deal at creation."""
    amount = Decimal(amount)
    fee = (amount * Decimal(fee_percent) / 100).quantize(CENTS, ROUND_HALF_UP)
    if fee_payer == FeePayer.BUYER:
        buyer_fee, seller_fee = fee, Decimal("0.00")
    elif fee_payer == FeePayer.SELLER:
        buyer_fee, seller_fee = Decimal("0.00"), fee
    else:
        buyer_fee = (fee / 2).quantize(CENTS, ROUND_HALF_UP)
        seller_fee = fee - buyer_fee
    return {
        "fee": fee,
        "buyer_fee": buyer_fee,
        "seller_fee": seller_fee,
        "buyer_pays": amount + buyer_fee,
        "seller_receives": amount - seller_fee,
    }


class Transaction(models.Model):
    reference = models.CharField(max_length=11, unique=True, default=new_reference, editable=False)

    # --- Agreed terms (fixed once accepted) ---
    title = models.CharField(max_length=120)
    description = models.TextField(max_length=2000)
    amount = models.DecimalField(max_digits=12, decimal_places=2)  # KES, the item price
    currency = models.CharField(max_length=3, default="KES", editable=False)
    fee_percent = models.DecimalField(max_digits=5, decimal_places=2)  # copied from settings at creation
    fee_payer = models.CharField(max_length=6, choices=FeePayer.choices)
    fee_amount = models.DecimalField(max_digits=12, decimal_places=2)
    dispatch_days = models.PositiveSmallIntegerField(
        help_text="Days the seller has to dispatch after the payment is secured.",
    )
    delivery_notes = models.CharField(max_length=500, blank=True)

    # --- People ---
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="transactions_created",
    )
    creator_side = models.CharField(max_length=6, choices=Side.choices)
    # The side the creator is not on stays empty until someone accepts.
    buyer = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True,
        related_name="purchases",
    )
    seller = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True,
        related_name="sales",
    )

    # --- State ---
    status = models.CharField(
        max_length=24, choices=TransactionStatus.choices, default=TransactionStatus.PENDING_ACCEPTANCE,
        db_index=True,
    )
    # Private link token. Whoever has it (and is eligible) may accept or decline.
    invite_token = models.CharField(max_length=64, unique=True, default=new_invite_token, editable=False)
    accept_by = models.DateTimeField()           # invitation expires after this
    accepted_at = models.DateTimeField(null=True, blank=True)
    pay_by = models.DateTimeField(null=True, blank=True)  # set on acceptance
    closed_at = models.DateTimeField(null=True, blank=True)
    close_reason = models.CharField(max_length=300, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(condition=models.Q(amount__gt=0), name="transaction_amount_positive"),
            models.CheckConstraint(
                condition=~models.Q(buyer=models.F("seller")) | models.Q(buyer__isnull=True),
                name="transaction_buyer_not_seller",
            ),
        ]

    def __str__(self):
        return f"{self.reference} · {self.title}"

    @property
    def invited_side(self):
        return Side.SELLER if self.creator_side == Side.BUYER else Side.BUYER

    @property
    def is_open(self):
        return self.status in OPEN_STATUSES

    def can_move_to(self, status):
        return status in ALLOWED_TRANSITIONS[TransactionStatus(self.status)]

    def is_party(self, user):
        return user.is_authenticated and user.pk in {self.created_by_id, self.buyer_id, self.seller_id}

    def side_of(self, user):
        if user.pk == self.buyer_id:
            return Side.BUYER
        if user.pk == self.seller_id:
            return Side.SELLER
        return None

    def fees(self):
        return fee_breakdown(self.amount, self.fee_percent, self.fee_payer)

    @property
    def deadline(self):
        """The next deadline that matters in the current status, if any."""
        if self.status == TransactionStatus.PENDING_ACCEPTANCE:
            return self.accept_by
        if self.status == TransactionStatus.AWAITING_PAYMENT:
            return self.pay_by
        return None

    def is_overdue(self, now=None):
        deadline = self.deadline
        return bool(deadline and (now or timezone.now()) >= deadline)


class TransactionEvent(models.Model):
    """One line of the deal's shared timeline and audit trail. Add-only:
    rows are never edited or deleted (save() and delete() refuse)."""

    class Action(models.TextChoices):
        CREATED = "created", "Deal created"
        ACCEPTED = "accepted", "Deal accepted"
        DECLINED = "declined", "Invitation declined"
        CANCELLED = "cancelled", "Deal cancelled"
        EXPIRED = "expired", "Deadline passed"
        STATUS_CHANGED = "status_changed", "Status changed"

    transaction = models.ForeignKey(Transaction, on_delete=models.CASCADE, related_name="events")
    action = models.CharField(max_length=20, choices=Action.choices)
    # Who did it. Empty = the system (for example an expired deadline).
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+",
    )
    from_status = models.CharField(max_length=24, choices=TransactionStatus.choices, blank=True)
    to_status = models.CharField(max_length=24, choices=TransactionStatus.choices, blank=True)
    note = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["created_at", "pk"]

    def __str__(self):
        return f"{self.get_action_display()} on {self.transaction.reference}"

    def save(self, *args, **kwargs):
        if self.pk is not None:
            raise ValidationError("Timeline events cannot be changed once written.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("Timeline events cannot be deleted.")
