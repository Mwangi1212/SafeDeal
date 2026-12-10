"""Deals between a buyer and a seller.

A deal is created by the buyer, the seller, or an agent (a broker who
arranges the deal for both of them). It is shared through private
invitation links: one link for the other side, or, for an agent's deal, one
link for the buyer and one for the seller. Once everyone has accepted, the
terms are fixed: a change means cancelling and creating a new deal.

The life of a deal:

  pending_acceptance -> awaiting_payment     everyone accepted
  awaiting_payment   -> payment_secured      buyer paid by M-Pesa into escrow
  payment_secured    -> awaiting_dispatch    (immediately; dispatch clock starts)
  awaiting_dispatch  -> shipped              seller recorded the dispatch
  shipped            -> delivered            seller or buyer recorded delivery
  delivered          -> awaiting_confirmation  (immediately; inspection clock starts)
  awaiting_confirmation -> release_pending   buyer confirmed, or inspection time ran out
  release_pending    -> completed            the release to the seller's wallet is confirmed
  any paid stage     -> disputed             buyer or seller opened a dispute
  awaiting_dispatch  -> refund_pending       seller missed the dispatch deadline or
                                             chose to refund; -> refunded once confirmed

Money itself is recorded in the wallet ledger (apps/wallet).

Only services.py changes a deal's status, and every change writes a
TransactionEvent (who, when, from -> to, why). The frontend only displays.
"""
import secrets
from decimal import ROUND_HALF_UP, Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone

# Unambiguous characters for references people read aloud (no 0/O, 1/I/L).
REFERENCE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
# M-Pesa moves whole shillings only, so prices and fees are whole shillings.
SHILLING = Decimal("1")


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
    RELEASE_PENDING = "release_pending", "Release pending"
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
    S.AWAITING_CONFIRMATION: {S.RELEASE_PENDING, S.DISPUTED},
    S.DISPUTED: {S.RELEASE_PENDING, S.REFUND_PENDING},
    S.RELEASE_PENDING: {S.COMPLETED},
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


class CreatorRole(models.TextChoices):
    """Who set the deal up. An agent arranges a deal between two other people."""
    BUYER = "buyer", "Buyer"
    SELLER = "seller", "Seller"
    AGENT = "agent", "Agent"


class FeePayer(models.TextChoices):
    BUYER = "buyer", "Buyer pays"
    SELLER = "seller", "Seller pays"
    SPLIT = "split", "Split 50/50"


def fee_breakdown(amount, fee_percent, fee_payer):
    """Fee and who pays what, in whole KES (rounded half up). Used for the
    live quote on the create form and stored on the deal at creation."""
    amount = Decimal(amount)
    fee = (amount * Decimal(fee_percent) / 100).quantize(SHILLING, ROUND_HALF_UP)
    if fee_payer == FeePayer.BUYER:
        buyer_fee, seller_fee = fee, Decimal("0")
    elif fee_payer == FeePayer.SELLER:
        buyer_fee, seller_fee = Decimal("0"), fee
    else:
        buyer_fee = (fee / 2).quantize(SHILLING, ROUND_HALF_UP)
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
    creator_side = models.CharField(max_length=6, choices=CreatorRole.choices)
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
    # For an agent's deal this is the buyer's link, and the seller gets their own.
    invite_token = models.CharField(max_length=64, unique=True, default=new_invite_token, editable=False)
    seller_invite_token = models.CharField(max_length=64, unique=True, null=True, blank=True, editable=False)
    # A deal a buyer started from a seller's personal link is sent straight
    # to that seller: only they can accept it, from the deal page.
    invited_user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="deal_invitations",
    )
    accept_by = models.DateTimeField()           # invitation expires after this
    accepted_at = models.DateTimeField(null=True, blank=True)
    pay_by = models.DateTimeField(null=True, blank=True)  # set on acceptance
    paid_at = models.DateTimeField(null=True, blank=True)
    dispatch_by = models.DateTimeField(null=True, blank=True)  # set when the payment is secured
    confirm_by = models.DateTimeField(null=True, blank=True)   # end of the buyer's inspection time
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
    def is_agent_deal(self):
        return self.creator_side == CreatorRole.AGENT

    @property
    def agent_id(self):
        return self.created_by_id if self.is_agent_deal else None

    @property
    def invited_side(self):
        """The side the (single) invitation link is for. Agent deals have two
        links: use side_for_token() for those."""
        return Side.SELLER if self.creator_side == CreatorRole.BUYER else Side.BUYER

    def side_for_token(self, token):
        """Which side an invitation link invites, or None if it isn't one of
        this deal's links."""
        if self.is_agent_deal and self.seller_invite_token and token == self.seller_invite_token:
            return Side.SELLER
        if token == self.invite_token:
            return self.invited_side
        return None

    def missing_sides(self):
        return [side for side, user_id in ((Side.BUYER, self.buyer_id), (Side.SELLER, self.seller_id)) if not user_id]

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
        if self.status == TransactionStatus.AWAITING_DISPATCH:
            return self.dispatch_by
        if self.status == TransactionStatus.AWAITING_CONFIRMATION:
            return self.confirm_by
        return None

    def is_overdue(self, now=None):
        deadline = self.deadline
        return bool(deadline and (now or timezone.now()) >= deadline)


class TransactionEvent(models.Model):
    """One line of the deal's shared timeline and audit trail. Add-only:
    rows are never edited or deleted (save() and delete() refuse)."""

    class Action(models.TextChoices):
        CREATED = "created", "Deal created"
        INVITED = "invited", "Seller invited"
        ACCEPTED = "accepted", "Deal accepted"
        DECLINED = "declined", "Invitation declined"
        CANCELLED = "cancelled", "Deal cancelled"
        EXPIRED = "expired", "Deadline passed"
        STATUS_CHANGED = "status_changed", "Status changed"
        PAYMENT_SECURED = "payment_secured", "Payment secured in escrow"
        DISPATCHED = "dispatched", "Item dispatched"
        DELIVERED = "delivered", "Item delivered"
        RELEASED = "released", "Payment release started"
        REFUND_STARTED = "refund_started", "Refund started"
        PAYOUT_SENT = "payout_sent", "Money credited to wallet"
        DISPUTE_OPENED = "dispute_opened", "Dispute opened"
        DISPUTE_RESOLVED = "dispute_resolved", "Dispute resolved"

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


class SellerInvitation(models.Model):
    """The seller a buyer invited by name, email and phone when creating a
    deal. SafeDeal emails them the invitation (email only: no SMS). The
    phone number is kept for the buyer's reference. The invitation link is
    the deal's own secure invite_token, so it
    expires with the deal (accept_by). Only a signed-in account with this
    email address can accept it (services.check_can_respond)."""

    transaction = models.OneToOneField(Transaction, on_delete=models.CASCADE, related_name="seller_invitation")
    name = models.CharField(max_length=150)
    email = models.EmailField()
    phone_number = models.CharField(max_length=16, blank=True)  # E.164, optional
    emailed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.transaction.reference} → {self.email}"

    @property
    def status(self):
        """pending, accepted, declined, expired or cancelled: worked out from
        the deal, so it can never disagree with it."""
        deal = self.transaction
        if deal.seller_id:
            return "accepted"
        if deal.status == TransactionStatus.PENDING_ACCEPTANCE:
            return "expired" if deal.is_overdue() else "pending"
        last = deal.events.filter(to_status=TransactionStatus.CANCELLED).last()
        if last and last.action == TransactionEvent.Action.DECLINED:
            return "declined"
        if last and last.action == TransactionEvent.Action.EXPIRED:
            return "expired"
        return "cancelled"
