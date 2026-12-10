"""Business rules for deals. The only code that changes a deal's status.

Every rule lives here, on the server, so it applies however the request
arrives (the React app, the admin, a management command). The frontend
only shows what this layer allows.

Deadlines are data: a deal past its deadline is moved on the next time
anyone looks at it (process_if_overdue), and the process_deadlines
management command does the rest on a schedule. No background worker is
needed for correctness.

  pending_acceptance past accept_by   -> cancelled (invitation expired)
  awaiting_payment past pay_by        -> cancelled (buyer did not pay)
  awaiting_dispatch past dispatch_by  -> refund_pending (seller did not dispatch)
  awaiting_confirmation past confirm_by -> completed (buyer did not object)
"""
import logging
from datetime import timedelta
from decimal import Decimal, InvalidOperation

from django.conf import settings
from django.db import transaction as db_transaction
from django.utils import timezone

from apps.accounts.models import User
from apps.notifications.services import Kind as NotifyKind
from apps.notifications.services import notify, notify_many

from .models import (
    CreatorRole,
    SellerInvitation,
    FeePayer,
    Side,
    Transaction,
    TransactionEvent,
    TransactionStatus,
    fee_breakdown,
    new_invite_token,
)

logger = logging.getLogger(__name__)
Action = TransactionEvent.Action
Status = TransactionStatus

# Give an M-Pesa prompt this long to finish before the payment deadline
# closes the deal.
PAYMENT_GRACE = timedelta(minutes=3)


class DealError(Exception):
    """A rule was broken. The message is safe to show to the user."""


def rules():
    """The current limits and deadlines, for the frontend's form and help text."""
    from apps.payments.services import payment_mode  # payments imports this module

    return {
        "currency": "KES",
        "fee_percent": settings.TRANSACTION_FEE_PERCENT,
        "min_amount": settings.TRANSACTION_MIN_AMOUNT,
        "max_amount": settings.TRANSACTION_MAX_AMOUNT,
        "accept_hours": settings.TRANSACTION_ACCEPT_HOURS,
        "pay_hours": settings.TRANSACTION_PAY_HOURS,
        "inspection_hours": settings.TRANSACTION_INSPECTION_HOURS,
        "dispatch_days_min": settings.TRANSACTION_DISPATCH_DAYS_MIN,
        "dispatch_days_max": settings.TRANSACTION_DISPATCH_DAYS_MAX,
        "fee_payer": FeePayer.BUYER,  # the buyer always pays SafeDeal's fee
        "payment_mode": payment_mode(),
    }


# --- Internal helpers -------------------------------------------------------

def _event(deal, action, actor=None, *, from_status="", to_status="", note=""):
    TransactionEvent.objects.create(
        transaction=deal, action=action, actor=actor,
        from_status=from_status, to_status=to_status, note=note[:500],
    )


def _transition(deal, new_status, actor, action, note=""):
    old = deal.status
    if not deal.can_move_to(new_status):
        raise DealError(
            f"A deal that is {deal.get_status_display().lower()} "
            f"cannot become {Status(new_status).label.lower()}."
        )
    deal.status = new_status
    if new_status in {Status.CANCELLED, Status.COMPLETED, Status.REFUNDED}:
        deal.closed_at = timezone.now()
        deal.close_reason = note[:300]
    deal.save()
    _event(deal, action, actor, from_status=old, to_status=new_status, note=note)
    logger.info("Deal %s: %s -> %s (%s)", deal.reference, old, new_status, action)
    if new_status == Status.CANCELLED:
        # Every way a deal can be cancelled (cancel, decline, expiry) passes
        # here, so this is the one place that emails about it. Sent after the
        # change is saved; emails.py makes sure nobody gets it twice.
        deal_id = deal.pk
        db_transaction.on_commit(lambda: _email_cancellation(deal_id))


def _name(user):
    return user.get_full_name() or "The other person"


def _link(deal):
    return f"/transactions/{deal.reference}"


def _everyone(deal):
    """Buyer, seller and (for an agent's deal) the agent."""
    return [deal.buyer, deal.seller, deal.created_by]


def _locked(deal):
    """Re-read the deal with a row lock, so two clicks (or two people) can't
    both accept, or accept and cancel, at the same moment."""
    return Transaction.objects.select_for_update().get(pk=deal.pk)


def _role_of(user):
    """The part a user can play, from their fixed account role."""
    if user.role in (User.Role.BUYER, User.Role.SELLER, User.Role.AGENT):
        return user.role
    raise DealError("Choose whether you are a buyer, a seller or an agent on your profile first.")


def _payment_in_progress(deal):
    return deal.payments.filter(status="pending", created_at__gte=timezone.now() - PAYMENT_GRACE).exists()


# --- Deadlines --------------------------------------------------------------

def _handle_overdue(deal):
    """Apply the deadline rule for the deal's current status (row locked)."""
    if deal.status == Status.PENDING_ACCEPTANCE:
        note = "The invitation was not accepted in time."
        _transition(deal, Status.CANCELLED, None, Action.EXPIRED, note)
        notify_many(_everyone(deal), NotifyKind.DEAL, f"Deal closed: {deal.title}", note, _link(deal))
    elif deal.status == Status.AWAITING_PAYMENT:
        if _payment_in_progress(deal):
            return  # the buyer is entering their PIN right now
        note = "Payment was not made in time."
        _transition(deal, Status.CANCELLED, None, Action.EXPIRED, note)
        notify_many(_everyone(deal), NotifyKind.DEAL, f"Deal closed: {deal.title}", note, _link(deal))
    elif deal.status == Status.AWAITING_DISPATCH:
        _start_refund(deal, None, "The seller did not dispatch the item in time, so the buyer is refunded.")
    elif deal.status == Status.AWAITING_CONFIRMATION:
        _complete(deal, None, "The inspection time ended without a dispute, so the payment was released.")


def process_if_overdue(deal):
    """Apply the deadline rule if the deal's deadline has passed. Safe to call
    on every read. Returns the (possibly updated) deal."""
    if not deal.is_overdue():
        return deal
    with db_transaction.atomic():
        deal = _locked(deal)
        if deal.is_overdue():  # still overdue after taking the lock
            _handle_overdue(deal)
    deal.refresh_from_db()  # a payout may have moved it on again
    return deal


def process_overdue_deals():
    """Apply every passed deadline. Returns how many deals changed."""
    count = 0
    for deal in Transaction.objects.filter(status__in=[
        Status.PENDING_ACCEPTANCE, Status.AWAITING_PAYMENT, Status.AWAITING_DISPATCH, Status.AWAITING_CONFIRMATION,
    ]):
        before = deal.status
        if process_if_overdue(deal).status != before:
            count += 1
    return count


def _clean_amount(value):
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        raise DealError("Enter the price as a number, for example 2500.")
    if amount != amount.to_integral_value():
        raise DealError("Enter the price in whole shillings: M-Pesa does not handle cents.")
    low, high = settings.TRANSACTION_MIN_AMOUNT, settings.TRANSACTION_MAX_AMOUNT
    if amount < low or amount > high:
        raise DealError(f"The price must be between KES {low:,.0f} and KES {high:,.0f}.")
    return amount.quantize(Decimal("1"))


def _email_cancellation(deal_id):
    from apps.notifications import emails

    emails.send_cancellation(deal_id)


def _email_invitation(deal_id):
    from apps.notifications import emails

    emails.send_invitation(deal_id)


def _mask_email(email):
    name, _, domain = email.partition("@")
    return f"{name[:1]}•••@{domain}"


# --- Creating and joining ---------------------------------------------------

def clean_terms(*, title, description, amount, dispatch_days, delivery_notes="", fee_payer=FeePayer.BUYER):
    """Check a deal's terms. Returns them ready to store, with the fee.
    The buyer always pays SafeDeal's fee (fee_payer is kept only so older
    callers keep working; anything but "buyer" is ignored)."""
    amount = _clean_amount(amount)
    fee_payer = FeePayer.BUYER
    low, high = settings.TRANSACTION_DISPATCH_DAYS_MIN, settings.TRANSACTION_DISPATCH_DAYS_MAX
    if not (low <= int(dispatch_days) <= high):
        raise DealError(f"Dispatch time must be between {low} and {high} days.")
    fee_percent = settings.TRANSACTION_FEE_PERCENT
    return {
        "title": title.strip(),
        "description": description.strip(),
        "amount": amount,
        "fee_percent": fee_percent,
        "fee_payer": fee_payer,
        "fee_amount": fee_breakdown(amount, fee_percent, fee_payer)["fee"],
        "dispatch_days": int(dispatch_days),
        "delivery_notes": delivery_notes.strip(),
        "accept_by": timezone.now() + timedelta(hours=settings.TRANSACTION_ACCEPT_HOURS),
    }


def clean_seller_details(buyer, *, name, email, phone=""):
    """Check the Seller Details a buyer typed. Returns (name, email, phone)."""
    from django.core.exceptions import ValidationError
    from django.core.validators import validate_email

    from apps.accounts.phone import normalize_phone

    name, email, phone = (name or "").strip(), (email or "").strip().lower(), (phone or "").strip()
    if not name:
        raise DealError("Enter the seller's full name.")
    try:
        validate_email(email)
    except ValidationError:
        raise DealError("Enter the seller's email address, for example name@gmail.com.") from None
    if email == buyer.email.lower():
        raise DealError("That's your own email address. Enter the seller's.")
    if phone:
        try:
            phone = normalize_phone(phone)
        except ValidationError as error:
            raise DealError(error.messages[0]) from None
    return name[:150], email, phone


@db_transaction.atomic
def create_deal(user, *, title, description, amount, dispatch_days, delivery_notes="", fee_payer=None,
                seller_name="", seller_email="", seller_phone=""):
    """Create a deal. A buyer names the seller (Seller Details): SafeDeal then
    emails them the invitation link."""
    role = _role_of(user)
    terms = clean_terms(title=title, description=description, amount=amount,
                        dispatch_days=dispatch_days, delivery_notes=delivery_notes)
    invite = None
    if role == CreatorRole.BUYER:
        invite = clean_seller_details(user, name=seller_name, email=seller_email, phone=seller_phone)
    # An existing seller account with that email sees the deal on their dashboard at once.
    existing_seller = (
        User.objects.filter(email__iexact=invite[1], role=User.Role.SELLER, is_active=True).first() if invite else None
    )
    deal = Transaction.objects.create(
        **terms,
        created_by=user,
        creator_side=role,
        buyer=user if role == CreatorRole.BUYER else None,
        seller=user if role == CreatorRole.SELLER else None,
        seller_invite_token=new_invite_token() if role == CreatorRole.AGENT else None,
        invited_user=existing_seller,
    )
    _event(deal, Action.CREATED, user, to_status=deal.status,
           note=f"Created by the {CreatorRole(role).label.lower()}.")
    if invite:
        name, email, phone = invite
        SellerInvitation.objects.create(transaction=deal, name=name, email=email, phone_number=phone)
        _event(deal, Action.INVITED, user, note=f"Invitation sent to {name} ({_mask_email(email)}).")
        if existing_seller:
            notify(existing_seller, NotifyKind.DEAL, f"New deal from {_name(user)}: {deal.title}",
                   "Review the terms and accept or decline.", _link(deal))
        deal_id = deal.pk
        db_transaction.on_commit(lambda: _email_invitation(deal_id))
    return deal


def link_seller_invitations(user):
    """A seller who joins SafeDeal (or confirms their email) after a buyer
    invited them: the waiting deals appear on their dashboard at once.
    Only verified email addresses count, so nobody can claim someone
    else's invitation by typing their address."""
    if user.role != User.Role.SELLER or not user.email_verified or not user.email:
        return 0
    waiting = Transaction.objects.filter(
        status=Status.PENDING_ACCEPTANCE, seller__isnull=True, invited_user__isnull=True,
        seller_invitation__email__iexact=user.email,
    ).select_related("created_by")
    linked = 0
    for deal in waiting:
        if deal.is_overdue():
            continue
        deal.invited_user = user
        deal.save(update_fields=["invited_user"])
        notify(user, NotifyKind.DEAL, f"New deal from {_name(deal.created_by)}: {deal.title}",
               "Review the terms and accept or decline.", _link(deal))
        linked += 1
    return linked


def check_can_respond(user, deal, side):
    """Why this user can't accept/decline the invitation for `side`, or None
    if they can. Used both to enforce the rules and to explain them on the
    invitation page."""
    if deal.status != Status.PENDING_ACCEPTANCE:
        return "This invitation is no longer open."
    if deal.is_overdue():
        return "This invitation has expired."
    if deal.invited_user_id and side == Side.SELLER and user.pk != deal.invited_user_id:
        return "This deal was sent to a different seller."
    invitation = getattr(deal, "seller_invitation", None)  # reverse one-to-one: missing = None
    if invitation and side == Side.SELLER and user.email.lower() != invitation.email.lower():
        return (f"This invitation was sent to {_mask_email(invitation.email)}. "
                "Sign in with that email address to accept it.")
    if user.pk == deal.created_by_id:
        if deal.is_agent_deal:
            return "You arranged this deal. Send this link to the person it is for."
        return "You created this deal. Send the link to the other person."
    if deal.side_of(user):
        return "You have already joined this deal."
    if (side == Side.BUYER and deal.buyer_id) or (side == Side.SELLER and deal.seller_id):
        return f"The {side.label.lower()} has already accepted this deal."
    try:
        role = _role_of(user)
    except DealError as error:
        return str(error)
    if role != side:
        article = "an" if role == User.Role.AGENT else "a"
        return (
            f"This link is for the {side.label.lower()}, "
            f"and your account is {article} {User.Role(role).label.lower()} account."
        )
    return None


def accept_invitation(user, deal, token):
    # Close an expired deal first, in its own step: raising an error below
    # would otherwise undo the expiry along with everything else.
    deal = process_if_overdue(deal)
    with db_transaction.atomic():
        return _accept(user, _locked(deal), token)


def _accept(user, deal, token):
    side = deal.side_for_token(token)
    problem = check_can_respond(user, deal, side)
    if problem:
        raise DealError(problem)

    if side == Side.BUYER:
        deal.buyer = user
    else:
        deal.seller = user
    note = f"Accepted by the {side.label.lower()}."

    if deal.missing_sides():  # an agent's deal still waiting for the other person
        deal.save()
        waiting = deal.missing_sides()[0].label.lower()
        _event(deal, Action.ACCEPTED, user, note=f"{note} Waiting for the {waiting}.")
        notify(deal.created_by, NotifyKind.DEAL, f"{_name(user)} accepted as the {side.label.lower()}: {deal.title}",
               f"Still waiting for the {waiting} to accept.", _link(deal))
        return deal

    now = timezone.now()
    deal.accepted_at = now
    deal.pay_by = now + timedelta(hours=settings.TRANSACTION_PAY_HOURS)
    _transition(deal, Status.AWAITING_PAYMENT, user, Action.ACCEPTED, note)
    notify_many(_everyone(deal), NotifyKind.DEAL, f"Deal accepted: {deal.title}",
                "Everyone has accepted. The deal now waits for the buyer's M-Pesa payment.", _link(deal),
                exclude=user)
    return deal


def decline_invitation(user, deal, token, reason=""):
    deal = process_if_overdue(deal)
    with db_transaction.atomic():
        return _decline(user, _locked(deal), token, reason)


def _decline(user, deal, token, reason):
    side = deal.side_for_token(token)
    problem = check_can_respond(user, deal, side)
    if problem:
        raise DealError(problem)
    note = f"Declined by the {side.label.lower()}."
    if reason.strip():
        note += f" Reason: {reason.strip()}"
    _transition(deal, Status.CANCELLED, user, Action.DECLINED, note)
    notify_many(_everyone(deal), NotifyKind.DEAL, f"Deal declined: {deal.title}", note, _link(deal), exclude=user)
    return deal


# --- Cancelling before payment ------------------------------------------------

CANCELLABLE = {Status.PENDING_ACCEPTANCE, Status.AWAITING_PAYMENT}


def check_can_cancel(user, deal):
    if deal.status not in CANCELLABLE:
        return "This deal can no longer be cancelled. Once the payment is secured, use a dispute instead."
    if deal.status == Status.PENDING_ACCEPTANCE and user.pk != deal.created_by_id:
        return "Only the person who created the deal can cancel it before it is accepted."
    if not (deal.side_of(user) or user.pk == deal.agent_id):
        return "Only the people on this deal can cancel it."
    if deal.status == Status.AWAITING_PAYMENT and _payment_in_progress(deal):
        return "An M-Pesa payment is in progress. Wait a few minutes for it to finish."
    return None


def _role_label(deal, user):
    side = deal.side_of(user)
    return side.label.lower() if side else "agent"


def cancel_deal(user, deal, reason=""):
    deal = process_if_overdue(deal)
    with db_transaction.atomic():
        deal = _locked(deal)
        problem = check_can_cancel(user, deal)
        if problem:
            raise DealError(problem)
        note = f"Cancelled by the {_role_label(deal, user)}."
        if reason.strip():
            note += f" Reason: {reason.strip()}"
        _transition(deal, Status.CANCELLED, user, Action.CANCELLED, note)
        notify_many(_everyone(deal), NotifyKind.DEAL, f"Deal cancelled: {deal.title}", note, _link(deal), exclude=user)
    return deal


# --- Payment (called by apps.payments) ----------------------------------------

def payment_secured(deal, payment):
    """The buyer's M-Pesa payment arrived in escrow. The caller holds the
    deal's row lock. Starts the seller's dispatch clock."""
    now = timezone.now()
    deal.paid_at = now
    receipt = f" M-Pesa receipt {payment.mpesa_receipt}." if payment.mpesa_receipt else ""
    _transition(deal, Status.PAYMENT_SECURED, None, Action.PAYMENT_SECURED,
                f"KES {payment.amount:,.0f} received from the buyer and held by SafeDeal.{receipt}")
    deal.dispatch_by = now + timedelta(days=deal.dispatch_days)
    _transition(deal, Status.AWAITING_DISPATCH, None, Action.STATUS_CHANGED,
                f"The seller has {deal.dispatch_days} {'day' if deal.dispatch_days == 1 else 'days'} to dispatch.")
    notify(deal.seller, NotifyKind.DEAL, f"Payment secured: {deal.title}",
           "The buyer's money is held by SafeDeal. You can now send the item and record the dispatch.",
           _link(deal))
    notify_many([deal.buyer, deal.created_by], NotifyKind.DEAL, f"Payment received: {deal.title}",
                "Your payment is held by SafeDeal until the item is delivered and confirmed.", _link(deal),
                exclude=deal.seller)


# --- Settlement (called by apps.wallet once the release or refund is confirmed) ---

def mark_completed(deal, note):
    """The release reached the seller's wallet: the deal is done. The caller
    holds the row lock."""
    _transition(deal, Status.COMPLETED, None, Action.PAYOUT_SENT, note)
    notify_many(_everyone(deal), NotifyKind.DEAL, f"Deal completed: {deal.title}", note, _link(deal))


def mark_refunded(deal, note):
    """The refund reached the buyer's wallet. The caller holds the row lock."""
    _transition(deal, Status.REFUNDED, None, Action.PAYOUT_SENT, note)
    notify_many(_everyone(deal), NotifyKind.DEAL, f"Refund completed: {deal.title}", note, _link(deal))


# --- Delivery -----------------------------------------------------------------

def _must_be(user, deal, side, action):
    if deal.side_of(user) != side:
        raise DealError(f"Only the {side.label.lower()} can {action}.")


@db_transaction.atomic
def mark_dispatched(user, deal, *, method, courier="", tracking_number="", note=""):
    from apps.shipments.models import Shipment

    deal = _locked(deal)
    _must_be(user, deal, Side.SELLER, "record the dispatch")
    if deal.status != Status.AWAITING_DISPATCH:
        raise DealError("The item can be marked as dispatched only after the payment is secured.")
    if method not in Shipment.Method.values:
        raise DealError("Choose how the item is being delivered.")
    if method == Shipment.Method.COURIER and not courier.strip():
        raise DealError("Enter the courier's name.")
    shipment = Shipment.objects.create(
        transaction=deal, method=method, courier=courier.strip(), tracking_number=tracking_number.strip(),
        note=note.strip(),
    )
    details = shipment.get_method_display()
    if shipment.courier:
        details += f": {shipment.courier}"
    if shipment.tracking_number:
        details += f", tracking number {shipment.tracking_number}"
    _transition(deal, Status.SHIPPED, user, Action.DISPATCHED, f"{details}.{' ' + shipment.note if shipment.note else ''}")
    notify_many([deal.buyer, deal.created_by], NotifyKind.DEAL, f"Your item is on its way: {deal.title}",
                details, _link(deal), exclude=user)
    return deal


def _start_inspection(deal, user, note):
    deal.shipment.delivered_at = timezone.now()
    deal.shipment.delivered_marked_by = user
    deal.shipment.save(update_fields=["delivered_at", "delivered_marked_by"])
    _transition(deal, Status.DELIVERED, user, Action.DELIVERED, note)
    deal.confirm_by = timezone.now() + timedelta(hours=settings.TRANSACTION_INSPECTION_HOURS)
    _transition(deal, Status.AWAITING_CONFIRMATION, None, Action.STATUS_CHANGED,
                f"The buyer has {settings.TRANSACTION_INSPECTION_HOURS} hours to inspect the item and "
                "confirm, or open a dispute.")


@db_transaction.atomic
def mark_delivered(user, deal):
    """Seller or buyer records that the item arrived. Starts the buyer's
    inspection time."""
    deal = _locked(deal)
    side = deal.side_of(user)
    if not side:
        raise DealError("Only the buyer or the seller can record the delivery.")
    if deal.status != Status.SHIPPED:
        raise DealError("Only a dispatched item can be marked as delivered.")
    _start_inspection(deal, user, f"Marked as delivered by the {side.label.lower()}.")
    if side == Side.SELLER:
        notify(deal.buyer, NotifyKind.DEAL, f"Delivered: {deal.title}",
               f"Check the item. Confirm it is as agreed, or open a dispute within "
               f"{settings.TRANSACTION_INSPECTION_HOURS} hours.", _link(deal))
    return deal


@db_transaction.atomic
def confirm_receipt(user, deal):
    """The buyer is happy: release the payment to the seller."""
    deal = _locked(deal)
    _must_be(user, deal, Side.BUYER, "confirm receipt")
    if deal.status == Status.SHIPPED:  # confirmed without marking delivered first
        _start_inspection(deal, user, "Received by the buyer.")
    if deal.status != Status.AWAITING_CONFIRMATION:
        raise DealError("You can confirm only after the item has been dispatched.")
    _complete(deal, user, "The buyer confirmed the item is as agreed.")
    return deal


def _complete(deal, actor, note, action=Action.RELEASED):
    """Start releasing the protected money to the seller (row locked). The
    deal is "release pending" until the release is confirmed; then the
    wallet marks it completed (mark_completed)."""
    from apps.wallet import services as wallet

    _transition(deal, Status.RELEASE_PENDING, actor, action, note)
    wallet.initiate_release(deal)


@db_transaction.atomic
def refund_by_seller(user, deal, reason=""):
    """The seller can't deliver after all: give the buyer their money back."""
    deal = _locked(deal)
    _must_be(user, deal, Side.SELLER, "refund the buyer")
    if deal.status != Status.AWAITING_DISPATCH:
        raise DealError("A refund can be started this way only before the item is dispatched.")
    note = "The seller cancelled and refunded the buyer."
    if reason.strip():
        note += f" Reason: {reason.strip()}"
    _start_refund(deal, user, note)
    return deal


def _start_refund(deal, actor, note, action=Action.REFUND_STARTED):
    """Start returning the protected money to the buyer (row locked). The
    deal is "refund pending" until the refund is confirmed (mark_refunded)."""
    from apps.wallet import services as wallet

    _transition(deal, Status.REFUND_PENDING, actor, action, note)
    notify_many(_everyone(deal), NotifyKind.DEAL, f"Refund started: {deal.title}", note, _link(deal), exclude=actor)
    wallet.initiate_refund(deal)


# --- Used by apps.disputes ------------------------------------------------------
# Disputes change a deal's status only through these, so the status rules and
# the deal's timeline apply. The caller holds the row lock (lock_deal) inside
# its own database transaction.

lock_deal = _locked


def mark_disputed(deal, user, note):
    _transition(deal, Status.DISPUTED, user, Action.DISPUTE_OPENED, note)


def settle_dispute(deal, staff_user, *, refund, note):
    """Staff decision: refund the buyer, or release the payment to the seller."""
    if refund:
        _start_refund(deal, staff_user, note, action=Action.DISPUTE_RESOLVED)
    else:
        _complete(deal, staff_user, note, action=Action.DISPUTE_RESOLVED)
